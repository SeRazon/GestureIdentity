import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import argparse
import csv
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from config import LSTM_WEIGHTS, MLP_WEIGHTS, SEQ_LEN
from ml.model_defs import PoseMLP, StageLSTM
from services.pose_features import FEATURE_NAMES, QUALITY_LABELS, STAGE_LABELS
def load_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
def report(title, y_true, y_pred, classes):
    acc = accuracy_score(y_true, y_pred)
    f1 = f1_score(y_true, y_pred, average="macro")
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(classes))))
    print(f"\n[{title}] acc={acc:.4f} macro_f1={f1:.4f}")
    print("混淆矩阵(行=真实, 列=预测):")
    print(f"{'':>16}" + "".join(f"{('pred_' + c):>16}" for c in classes))
    for i, c in enumerate(classes):
        print(f"{('true_' + c):>16}" + "".join(f"{v:>16d}" for v in cm[i]))
    return acc, f1
def train_loop(model, Xtr, ytr, Xva, yva, epochs, batch, lr):
    ds = TensorDataset(torch.tensor(Xtr, dtype=torch.float32), torch.tensor(ytr, dtype=torch.long))
    dl = DataLoader(ds, batch_size=batch, shuffle=True)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    crit = nn.CrossEntropyLoss()
    n_par = sum(p.numel() for p in model.parameters())
    print(f"参数量 {n_par}")
    for ep in range(epochs):
        model.train()
        tot = 0.0
        for xb, yb in dl:
            opt.zero_grad()
            loss = crit(model(xb), yb)
            loss.backward()
            opt.step()
            tot += float(loss) * len(yb)
        if ep == 0 or (ep + 1) % max(1, epochs // 5) == 0:
            model.eval()
            with torch.no_grad():
                pred = model(torch.tensor(Xva, dtype=torch.float32)).argmax(1).numpy()
            print(f"epoch {ep + 1}/{epochs} loss={tot / len(ds):.4f} val_acc={accuracy_score(yva, pred):.4f}")
    model.eval()
    with torch.no_grad():
        return model(torch.tensor(Xva, dtype=torch.float32)).argmax(1).numpy()
def train_mlp(data_path, epochs, batch, lr, seed, out_path):
    rows = load_rows(data_path)
    classes = QUALITY_LABELS
    X = np.array([[float(r[n]) for n in FEATURE_NAMES] for r in rows], dtype=np.float64)
    y = np.array([classes.index(r["label"]) for r in rows], dtype=np.int64)
    Xtr, Xva, ytr, yva = train_test_split(X, y, test_size=0.2, random_state=seed, stratify=y)
    mean, std = Xtr.mean(0), Xtr.std(0) + 1e-8
    model = PoseMLP(X.shape[1], 64, len(classes))
    pred = train_loop(model, (Xtr - mean) / std, ytr, (Xva - mean) / std, yva, epochs, batch, lr)
    report("MLP 静态姿态质量", yva, pred, classes)
    torch.save({"model_state": model.state_dict(), "model_type": "mlp", "input_dim": int(X.shape[1]), "hidden": 64, "classes": classes, "feature_names": FEATURE_NAMES, "feature_mean": mean.tolist(), "feature_std": std.tolist()}, out_path)
    print(f"权重已保存 -> {out_path}")
def load_sequences(path):
    seqs = {}
    for r in load_rows(path):
        seqs.setdefault(r["seq_id"], []).append(r)
    out = []
    for sid, items in seqs.items():
        items.sort(key=lambda r: int(r["frame_idx"]))
        X = np.array([[float(r[n]) for n in FEATURE_NAMES] for r in items], dtype=np.float64)
        out.append((sid, X, [r["label"] for r in items]))
    return out
def make_windows(seqs, seq_len, stride):
    Xs, ys = [], []
    for sid, X, y in seqs:
        for s in range(0, len(y) - seq_len + 1, stride):
            Xs.append(X[s:s + seq_len])
            ys.append(y[s + seq_len - 1])                  # 窗口末帧标签=当前阶段
    return np.asarray(Xs, dtype=np.float64), np.asarray(ys)
def train_lstm(data_path, epochs, batch, lr, seed, seq_len, out_path):
    seqs = load_sequences(data_path)
    classes = STAGE_LABELS
    ids = list(range(len(seqs)))
    tr_ids, va_ids = train_test_split(ids, test_size=0.2, random_state=seed)  # 按序列切分防泄漏
    Xtr, ytr = make_windows([seqs[i] for i in tr_ids], seq_len, 8)
    Xva, yva = make_windows([seqs[i] for i in va_ids], seq_len, 8)
    ytr = np.array([classes.index(t) for t in ytr], dtype=np.int64)
    yva_i = np.array([classes.index(t) for t in yva], dtype=np.int64)
    mean, std = Xtr.reshape(-1, Xtr.shape[-1]).mean(0), Xtr.reshape(-1, Xtr.shape[-1]).std(0) + 1e-8
    model = StageLSTM(Xtr.shape[-1], 32, 1, len(classes))
    pred = train_loop(model, (Xtr - mean) / std, ytr, (Xva - mean) / std, yva_i, epochs, batch, lr)
    report("LSTM 动作阶段", yva_i, pred, classes)
    torch.save({"model_state": model.state_dict(), "model_type": "lstm", "input_dim": int(Xtr.shape[-1]), "hidden": 32, "n_layers": 1, "seq_len": seq_len, "classes": classes, "feature_names": FEATURE_NAMES, "feature_mean": mean.tolist(), "feature_std": std.tolist()}, out_path)
    print(f"权重已保存 -> {out_path}")
def main():
    ap = argparse.ArgumentParser(description="训练姿态评估模型(MLP + LSTM)")
    ap.add_argument("--task", default="both", choices=["mlp", "lstm", "both"])
    ap.add_argument("--static-data", default=str(Path(__file__).resolve().parents[1] / "data" / "mock_static.csv"))
    ap.add_argument("--seq-data", default=str(Path(__file__).resolve().parents[1] / "data" / "mock_seq.csv"))
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--seq-len", type=int, default=SEQ_LEN)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    if args.task in ("mlp", "both"):
        print("=== 训练 MLP 静态姿态质量分类 ===")
        train_mlp(args.static_data, args.epochs, args.batch, args.lr, args.seed, MLP_WEIGHTS)
    if args.task in ("lstm", "both"):
        print("=== 训练 LSTM 动作阶段识别 ===")
        train_lstm(args.seq_data, args.epochs, args.batch, args.lr, args.seed, args.seq_len, LSTM_WEIGHTS)
if __name__ == "__main__":
    main()
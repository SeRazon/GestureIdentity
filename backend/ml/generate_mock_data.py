import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # 支持直接 python ml/xxx.py 运行
import argparse
import csv
import numpy as np
from services.pose_features import FEATURE_NAMES, csv_header
RANGES = {"knee_l": (60, 178), "knee_r": (60, 178), "hip_l": (35, 178), "hip_r": (35, 178), "elbow_l": (55, 178), "elbow_r": (55, 178), "arm_torso_l": (8, 178), "arm_torso_r": (8, 178), "torso_lean": (0, 55), "neck_tilt": (0, 35), "knee_dev_l": (0, 0.3), "knee_dev_r": (0, 0.3), "shoulder_drop": (0, 0.2), "shoulder_width": (0.02, 1.0), "body_line": (125, 188), "hip_line_dev": (-0.3, 0.3), "head_forward": (-0.15, 0.55)}
GOOD = {"knee_dev_l": (0, 0.06), "knee_dev_r": (0, 0.06), "torso_lean": (0, 25), "neck_tilt": (0, 12), "shoulder_drop": (0, 0.04), "hip_line_dev": (-0.05, 0.05), "head_forward": (-0.1, 0.15), "body_line": (168, 188)}
MILD = {"knee_dev_l": (0.04, 0.12), "knee_dev_r": (0.04, 0.12), "torso_lean": (15, 35), "neck_tilt": (8, 20), "shoulder_drop": (0.02, 0.08), "hip_line_dev": (-0.1, 0.1), "head_forward": (0.1, 0.28), "body_line": (155, 175)}
BAD = {"knee_dev_l": (0.12, 0.3), "knee_dev_r": (0.12, 0.3), "torso_lean": (30, 55), "neck_tilt": (18, 35), "shoulder_drop": (0.08, 0.2), "hip_line_dev": (0.12, 0.3), "head_forward": (0.25, 0.55), "body_line": (125, 160)}
BUDGETS = [GOOD, MILD, BAD]
QUALITY_NAMES = ["good", "mild", "bad"]
STAGE_TH = {"squat": (155.0, 130.0), "pushup": (155.0, 115.0)}   # 与评估器阈值一致
def sample_features(rng, quality):
    f = {n: float(rng.uniform(lo, hi)) for n, (lo, hi) in RANGES.items()}
    for n, (lo, hi) in BUDGETS[quality].items():
        f[n] = float(rng.uniform(lo, hi))
    if quality == 2 and rng.random() < 0.5:
        f["hip_line_dev"] = -abs(f["hip_line_dev"])             # 塌腰/撅臀双向覆盖
    return np.array([f[n] for n in FEATURE_NAMES], dtype=np.float64)
def gen_cycle_features(rng, kind, prim, t):
    p = prim[t] + rng.normal(0, 2.5)
    if kind == "squat":
        knee, hip = p, 0.8 * p + 25 + rng.normal(0, 4)
        elbow, arm = 165 + rng.normal(0, 5), 60 + rng.normal(0, 8)
        torso = 12 + (170 - p) * 0.12 + rng.normal(0, 2.5)      # 下蹲时躯干略前倾
        neck, bline = 6 + rng.normal(0, 2), 178 + rng.normal(0, 2)
        hfwd = 0.06 + rng.normal(0, 0.03)
    else:
        elbow, arm = p, p * 0.55 + 20 + rng.normal(0, 5)
        knee, hip = 172 + rng.normal(0, 3), 172 + rng.normal(0, 4)
        torso, neck = 3 + rng.normal(0, 1.5), 8 + rng.normal(0, 2.5)
        bline, hfwd = 178 + rng.normal(0, 1.6), 0.1 + rng.normal(0, 0.03)
    sw = abs(rng.normal(0.55, 0.12)) if kind == "squat" else abs(rng.normal(0.1, 0.04))  # 正面/侧视肩宽
    vals = [knee + rng.normal(0, 1.5), knee + rng.normal(0, 1.5), hip + rng.normal(0, 2), hip + rng.normal(0, 2), elbow + rng.normal(0, 1.5), elbow + rng.normal(0, 1.5), arm + rng.normal(0, 3), arm + rng.normal(0, 3), max(0.0, torso), max(0.0, neck), abs(rng.normal(0.03, 0.015)), abs(rng.normal(0.03, 0.015)), abs(rng.normal(0.02, 0.012)), sw, bline, float(np.clip(rng.normal(0.01, 0.012), -0.05, 0.05)), hfwd]
    return np.clip(np.array(vals, dtype=np.float64), [RANGES[n][0] for n in FEATURE_NAMES], [RANGES[n][1] for n in FEATURE_NAMES])
def gen_cycle(rng, kind, T=48):
    xs = [0, 11, 21, 33, 43, T - 1]
    ys = [168, 168, 84, 84, 168, 168] if kind == "squat" else [166, 166, 82, 82, 166, 166]
    prim = np.interp(np.arange(T), xs, ys)                      # 主角度平滑曲线
    up_th, down_th = STAGE_TH[kind]
    rows = []
    for t in range(T):
        v = prim[t]
        stage = "up" if v >= up_th else ("down" if v <= down_th else "transition")
        rows.append((t, stage, gen_cycle_features(rng, kind, prim, t)))
    return rows
def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(csv_header())
        w.writerows(rows)
def main():
    ap = argparse.ArgumentParser(description="生成模拟关键点特征数据集")
    ap.add_argument("--static-per-class", type=int, default=300)
    ap.add_argument("--seq-per-kind", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parents[1] / "data"))
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    static_rows = []
    for q in range(3):
        for i in range(args.static_per_class):
            feats = sample_features(rng, q)
            static_rows.append([f"mock_static_{q}_{i:05d}", 0, QUALITY_NAMES[q]] + [round(float(v), 4) for v in feats])
    write_csv(out / "mock_static.csv", static_rows)
    seq_rows = []
    for kind in ("squat", "pushup"):
        for k in range(args.seq_per_kind):
            sid = f"mock_{kind}_{k:04d}"
            for t, stage, feats in gen_cycle(rng, kind):
                seq_rows.append([sid, t, stage] + [round(float(v), 4) for v in feats])
    write_csv(out / "mock_seq.csv", seq_rows)
    print(f"静态样本 {len(static_rows)} 条 -> {out / 'mock_static.csv'}")
    print(f"时序帧 {len(seq_rows)} 条({args.seq_per_kind * 2} 条序列) -> {out / 'mock_seq.csv'}")
if __name__ == "__main__":
    main()
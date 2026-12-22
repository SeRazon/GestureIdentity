import numpy as np
from pathlib import Path
from config import LSTM_WEIGHTS, MLP_WEIGHTS, SEQ_LEN
from ml.model_defs import PoseMLP, StageLSTM, torch
from services.pose_features import QUALITY_LABELS, STAGE_LABELS
class MlpClassifier:
    def __init__(self, path=MLP_WEIGHTS):
        self.available = False
        self.classes = QUALITY_LABELS
        if torch is None or not Path(path).exists():
            return
        ck = torch.load(path, map_location="cpu", weights_only=True)
        self.model = PoseMLP(ck["input_dim"], ck["hidden"], len(ck["classes"]))
        self.model.load_state_dict(ck["model_state"])
        self.model.eval()
        self.mean = np.asarray(ck["feature_mean"], dtype=np.float64)
        self.std = np.asarray(ck["feature_std"], dtype=np.float64)
        self.classes = ck["classes"]
        self.available = True
    def predict_proba(self, feats):
        if not self.available:
            return None
        x = (feats - self.mean) / (self.std + 1e-8)       # 用训练集统计量归一化
        with torch.no_grad():
            t = torch.from_numpy(x.astype(np.float32)).unsqueeze(0)
            return self.model(t).softmax(dim=1)[0].numpy()
class LstmStageClassifier:
    def __init__(self, path=LSTM_WEIGHTS, seq_len=SEQ_LEN):
        self.available = False
        self.seq_len = seq_len
        self.classes = STAGE_LABELS
        if torch is None or not Path(path).exists():
            return
        ck = torch.load(path, map_location="cpu", weights_only=True)
        self.seq_len = ck["seq_len"]
        self.model = StageLSTM(ck["input_dim"], ck["hidden"], ck.get("n_layers", 1), len(ck["classes"]))
        self.model.load_state_dict(ck["model_state"])
        self.model.eval()
        self.mean = np.asarray(ck["feature_mean"], dtype=np.float64)
        self.std = np.asarray(ck["feature_std"], dtype=np.float64)
        self.classes = ck["classes"]
        self.available = True
    def predict_window(self, feats_list):
        if not self.available or len(feats_list) < self.seq_len:
            return None, 0.0
        x = (np.asarray(feats_list[-self.seq_len:], dtype=np.float64) - self.mean) / (self.std + 1e-8)
        with torch.no_grad():
            t = torch.from_numpy(x.astype(np.float32)).unsqueeze(0)
            p = self.model(t).softmax(dim=1)[0].numpy()
        i = int(p.argmax())
        return self.classes[i], float(p[i])
class _Bundle:
    def __init__(self):
        self.mlp = MlpClassifier()
        self.lstm = LstmStageClassifier()
        self.inference = "hybrid" if (self.mlp.available or self.lstm.available) else "rule"
_BUNDLE = None
def get_ml():
    global _BUNDLE
    if _BUNDLE is None:
        _BUNDLE = _Bundle()
    return _BUNDLE
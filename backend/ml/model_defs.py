import os

if os.environ.get("GESTURE_ENABLE_TORCH") != "0":
    try:
        import torch
        import torch.nn as nn
    except Exception:
        torch = None
        nn = None
else:
    # 生产默认不导入大型训练依赖；训练脚本不经过 desktop.runtime，仍可正常使用。
    torch = None
    nn = None
if nn is not None:
    class PoseMLP(nn.Module):
        def __init__(self, in_dim, hidden, n_classes):
            super().__init__()
            self.net = nn.Sequential(nn.Linear(in_dim, hidden), nn.ReLU(), nn.Dropout(0.1), nn.Linear(hidden, hidden // 2), nn.ReLU(), nn.Linear(hidden // 2, n_classes))
        def forward(self, x):
            return self.net(x)
    class StageLSTM(nn.Module):
        def __init__(self, in_dim, hidden, n_layers, n_classes):
            super().__init__()
            self.lstm = nn.LSTM(in_dim, hidden, n_layers, batch_first=True)
            self.fc = nn.Linear(hidden, n_classes)
        def forward(self, x):
            o, _ = self.lstm(x)
            return self.fc(o[:, -1])                     # 取末帧输出判当前阶段
else:
    PoseMLP = None
    StageLSTM = None
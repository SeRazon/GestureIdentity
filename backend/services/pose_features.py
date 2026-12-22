import numpy as np
P_IDX = {"nose": 0, "ear_l": 7, "ear_r": 8, "sh_l": 11, "sh_r": 12, "el_l": 13, "el_r": 14, "wr_l": 15, "wr_r": 16, "hip_l": 23, "hip_r": 24, "knee_l": 25, "knee_r": 26, "ank_l": 27, "ank_r": 28}
FEATURE_NAMES = ["knee_l", "knee_r", "hip_l", "hip_r", "elbow_l", "elbow_r", "arm_torso_l", "arm_torso_r", "torso_lean", "neck_tilt", "knee_dev_l", "knee_dev_r", "shoulder_drop", "shoulder_width", "body_line", "hip_line_dev", "head_forward"]
QUALITY_LABELS = ["good", "mild", "bad"]
STAGE_LABELS = ["up", "down", "transition"]
ESSENTIAL_IDX = (11, 12, 23, 24)          # 双肩 + 双髋：坐姿核心指标的最低要求
HEAD_IDX = (0, 7, 8)                        # 鼻/双耳，至少一个可见才判颈前倾

def landmarks_visible(ui, idxs, th=0.45):
    """ui 为 [{v:...}] 列表；返回这些关键点是否都达到可见阈值。"""
    if not ui:
        return False
    for i in idxs:
        if i >= len(ui):
            return False
        if float(ui[i].get("v") or 0.0) < th:
            return False
    return True

def view_state(ui):
    """ok=髋部可见可评全指标；upper=仅上半身可评颈肩；none=没人/肩膀不全。"""
    if not ui:
        return "none"
    if not landmarks_visible(ui, (11, 12), 0.45):
        return "none"
    if not any(float(ui[i].get("v") or 0.0) >= 0.30 for i in HEAD_IDX if i < len(ui)):
        return "none"
    if landmarks_visible(ui, (23, 24), 0.45):
        return "ok"
    return "upper"

def upper_angles(kp):
    """仅上半身可用的两项：颈前倾(度) 与 高低肩(肩宽归一)。"""
    sh_m = (kp["sh_l"] + kp["sh_r"]) / 2
    ear_m = (kp["ear_l"] + kp["ear_r"]) / 2
    width = abs(float(kp["sh_l"][0] - kp["sh_r"][0])) + 1e-9
    return {"neck_tilt": round(angle_vertical(sh_m, ear_m), 3),
            "shoulder_drop": round(abs(float(kp["sh_l"][1] - kp["sh_r"][1])) / width, 3)}

def keypoints_from_landmarks(lm, aspect):
    pts = {}
    for name, idx in P_IDX.items():
        p = lm[idx]
        pts[name] = np.array([p.x * aspect, p.y], dtype=np.float64)  # x 按宽高比校正，角度才不失真
    return pts
def angle_3pt(a, b, c):
    v1 = a - b
    v2 = c - b
    n = np.linalg.norm(v1) * np.linalg.norm(v2)
    if n < 1e-9:
        return 0.0
    return float(np.degrees(np.arccos(np.clip(np.dot(v1, v2) / n, -1.0, 1.0))))
def angle_vertical(a, b):
    v = b - a
    n = np.linalg.norm(v)
    if n < 1e-9:
        return 0.0
    return float(np.degrees(np.arccos(np.clip(abs(v[1]) / n, -1.0, 1.0))))
def line_offset(p, a, b):
    # p 相对直线 a->b 的带符号偏移(线长归一)：图坐标 y 向下，>0 位于行进右侧
    v = b - a
    n2 = float(np.dot(v, v))
    if n2 < 1e-9:
        return 0.0
    d = p - a
    return float((v[0] * d[1] - v[1] * d[0]) / n2)
def vertical_offset(p, a, b):
    # p 相对直线 a->b 的带符号竖直偏移（图坐标 y 向下）：>0 低于连线(塌腰方向)，与人物朝向无关
    v = b - a
    if abs(v[0]) < 1e-9:
        return float((p[1] - a[1]) / (np.linalg.norm(v) + 1e-9))
    y_line = a[1] + (p[0] - a[0]) / v[0] * v[1]
    return float((p[1] - y_line) / (np.linalg.norm(v) + 1e-9))
def compute_features(kp):
    sh_m = (kp["sh_l"] + kp["sh_r"]) / 2
    hip_m = (kp["hip_l"] + kp["hip_r"]) / 2
    ank_m = (kp["ank_l"] + kp["ank_r"]) / 2
    ear_m = (kp["ear_l"] + kp["ear_r"]) / 2
    torso_len = float(np.linalg.norm(sh_m - hip_m)) + 1e-9
    feats = [
        angle_3pt(kp["hip_l"], kp["knee_l"], kp["ank_l"]),          # 膝角
        angle_3pt(kp["hip_r"], kp["knee_r"], kp["ank_r"]),
        angle_3pt(kp["sh_l"], kp["hip_l"], kp["knee_l"]),           # 髋角
        angle_3pt(kp["sh_r"], kp["hip_r"], kp["knee_r"]),
        angle_3pt(kp["sh_l"], kp["el_l"], kp["wr_l"]),              # 肘角
        angle_3pt(kp["sh_r"], kp["el_r"], kp["wr_r"]),
        angle_3pt(kp["el_l"], kp["sh_l"], kp["hip_l"]),             # 臂-躯干
        angle_3pt(kp["el_r"], kp["sh_r"], kp["hip_r"]),
        angle_vertical(hip_m, sh_m),                                 # 躯干前倾
        angle_vertical(sh_m, ear_m),                                 # 颈前倾
        abs(kp["knee_l"][0] - kp["ank_l"][0]) / (float(np.linalg.norm(kp["hip_l"] - kp["ank_l"])) + 1e-9),  # 膝-踝横偏(正面=内扣)
        abs(kp["knee_r"][0] - kp["ank_r"][0]) / (float(np.linalg.norm(kp["hip_r"] - kp["ank_r"])) + 1e-9),
        abs(kp["sh_l"][1] - kp["sh_r"][1]) / (abs(float(kp["sh_l"][0] - kp["sh_r"][0])) + 1e-9),  # 高低肩：与上半身模式统一按肩宽归一
        abs(kp["sh_l"][0] - kp["sh_r"][0]) / torso_len,             # 肩宽(视角判定:正面大/侧面小)
        angle_3pt(sh_m, hip_m, ank_m),                              # 肩-髋-踝直线度
        vertical_offset(hip_m, sh_m, ank_m),                        # 髋竖直偏移: >0 塌腰向, <0 撅臀向(与朝向无关)
        (ear_m[0] - sh_m[0]) / torso_len,                           # 头前移(探颈)
    ]
    return np.array(feats, dtype=np.float64)
def features_to_dict(feats):
    return {k: round(float(v), 3) for k, v in zip(FEATURE_NAMES, feats)}
def csv_header():
    return ["seq_id", "frame_idx", "label"] + FEATURE_NAMES
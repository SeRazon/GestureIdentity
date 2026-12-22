import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import argparse
import csv
import time
import cv2
from services.pose_estimator import PoseEstimator, resize_frame
from services.pose_features import compute_features, csv_header
def draw_kp(frame, kp):
    h = frame.shape[0]
    for p in kp.values():
        cv2.circle(frame, (int(p[0] * h), int(p[1] * h)), 4, (0, 200, 255), -1)  # 特征坐标已乘宽高比，*h 还原像素
def main():
    ap = argparse.ArgumentParser(description="摄像头采集关键点特征到 CSV")
    ap.add_argument("--mode", default="squat", choices=["squat", "pushup", "posture"])
    ap.add_argument("--label", required=True, help="标签：good/mild/bad 或 up/down/transition")
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(__file__).resolve().parents[1] / "data" / f"collect_{args.mode}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    new_file = not out.exists()
    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        print(f"无法打开摄像头 {args.camera}")
        return
    seq_id = f"{args.mode}_{args.label}_{int(time.time())}"
    n = 0
    t0 = time.time()
    with PoseEstimator() as est, out.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(csv_header())
        while time.time() - t0 < args.seconds:
            ok, frame = cap.read()
            if not ok:
                break
            frame = resize_frame(frame)
            kp, _ = est.process(frame)
            if kp is not None:
                feats = compute_features(kp)
                w.writerow([seq_id, n, args.label] + [round(float(v), 4) for v in feats])
                n += 1
                draw_kp(frame, kp)
                cv2.putText(frame, f"{args.label} n={n} left={args.seconds - (time.time() - t0):.0f}s", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 220, 255), 2)
            else:
                cv2.putText(frame, "no pose", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            cv2.imshow("collect (q=quit)", frame)
            if cv2.waitKey(1) & 0xFF in (27, ord("q")):
                break
    cap.release()
    cv2.destroyAllWindows()
    print(f"采集完成：{n} 帧 -> {out}")
if __name__ == "__main__":
    main()
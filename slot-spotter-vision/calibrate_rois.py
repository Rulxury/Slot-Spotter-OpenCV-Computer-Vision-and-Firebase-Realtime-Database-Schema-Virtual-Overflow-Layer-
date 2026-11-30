import json
import time
import cv2

# Configuration: Camera Index (1 for USB/Phone camera, fallback to 0 or 2)
CAMERA_INDEX = 1

def run_calibration():
    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open camera at index {CAMERA_INDEX}. Verify USB connection.")

    # Warm up camera sensor to let auto-exposure settle
    print("[INFO] Warming up overhead camera feed...")
    for _ in range(20):
        ret, frame = cap.read()
        time.sleep(0.03)

    cap.release()
    if not ret or frame is None:
        raise RuntimeError("Camera opened but failed to capture a valid frame.")

    print("\n=== ROI CALIBRATION INSTRUCTIONS ===")
    print("1. Drag a rectangle inside Slot A1, then press SPACE or ENTER.")
    print("2. Repeat in order for Slots A2 through A8.")
    print("3. Press ESC after selecting all 8 slots.\n")

    boxes = cv2.selectROIs(
        "Draw 8 Parking Slots (A1 -> A8), then press ESC",
        frame,
        showCrosshair=True,
        fromCenter=False
    )
    cv2.destroyAllWindows()

    if len(boxes) != 8:
        print(f"[WARNING] Selected {len(boxes)} boxes. Exactly 8 slots are recommended.")

    rois = {}
    for idx, (x, y, w, h) in enumerate(boxes, start=1):
        rois[f"slot_{idx}"] = [int(x), int(y), int(w), int(h)]

    with open("rois.json", "w") as f:
        json.dump(rois, f, indent=2)

    print(f"[SUCCESS] Saved {len(rois)} slot coordinates to rois.json!")

if __name__ == "__main__":
    run_calibration()

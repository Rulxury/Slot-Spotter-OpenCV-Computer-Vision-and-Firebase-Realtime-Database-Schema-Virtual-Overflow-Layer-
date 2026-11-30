import json
import time
import cv2
import numpy as np
import firebase_admin
from firebase_admin import credentials, db

# --- SYSTEM CONFIGURATION ---
CAMERA_INDEX = 1
DATABASE_URL = "https://slot-spotter-demo-default-rtdb.asia-southeast1.firebasedatabase.app"
SERVICE_ACCOUNT_KEY = "serviceAccountKey.json"

# Algorithmic Parameters
PIXEL_DIFF_THRESH = 35     # Pixel intensity difference threshold (0-255)
OCCUPANCY_RATIO = 0.18     # 18% of area change triggers candidate occupancy
DEBOUNCE_FRAMES = 10       # 10 consecutive frames required to confirm state change

def initialize_firebase():
    """Initializes Firebase Admin SDK connection."""
    cred = credentials.Certificate(SERVICE_ACCOUNT_KEY)
    firebase_admin.initialize_app(cred, {"databaseURL": DATABASE_URL})
    print("[INFO] Connected to Firebase Realtime Database.")

def seed_database_schema(slot_keys):
    """Ensures database nodes for Zone A and Zone B exist with correct structure."""
    zone_a_ref = db.reference("zones/zone_a")
    slots_ref = zone_a_ref.child("slots")
    zone_b_ref = db.reference("zones/zone_b_overflow")

    initial_slots = {}
    for idx, slot_key in enumerate(slot_keys, start=1):
        initial_slots[slot_key] = {
            "occupied": False,
            "distance_m": idx * 10,  # Slot A1 = 10m, Slot A8 = 80m from entrance
            "label": f"A{idx}",
        }

    zone_a_ref.set({
        "name": "Zone A — Engineering & FT Parking",
        "lat": -0.914521,
        "lng": 100.458214,
        "slots": initial_slots,
    })

    zone_b_ref.set({
        "name": "Zone B — Rectorate Overflow Lot",
        "lat": -0.913890,
        "lng": 100.459610,
        "available_count": 14,
    })
    print("[INFO] Database schema initialized/seeded successfully.")
    return slots_ref

def capture_baseline(cap):
    """Captures and returns a smooth grayscale baseline frame."""
    print("[INFO] Capturing clean baseline image. Ensure board is empty...")
    for _ in range(20):
        ret, frame = cap.read()
        time.sleep(0.03)
    if not ret or frame is None:
        raise RuntimeError("Failed to capture valid frame for baseline.")
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.GaussianBlur(gray, (11, 11), 0)

def main():
    # Load slot coordinates from calibration file
    try:
        with open("rois.json", "r") as f:
            slot_rois = json.load(f)
    except FileNotFoundError:
        raise FileNotFoundError("rois.json missing! Run calibrate_rois.py first.")

    initialize_firebase()
    slots_ref = seed_database_schema(list(slot_rois.keys()))

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open camera index {CAMERA_INDEX}.")

    baseline_gray = capture_baseline(cap)

    # State trackers for debouncing
    confirmed_state = {slot: False for slot in slot_rois}
    streak_counter = {slot: 0 for slot in slot_rois}

    print("\n=== VISION BACKEND LIVE ===")
    print("Place/remove miniature cars on the board.")
    print("Press 'b' to re-calibrate baseline | Press 'q' to quit.\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("[ERROR] Camera feed lost. Exiting loop.")
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blurred_gray = cv2.GaussianBlur(gray, (11, 11), 0)

        # Difference computation
        diff = cv2.absdiff(baseline_gray, blurred_gray)
        _, thresh = cv2.threshold(diff, PIXEL_DIFF_THRESH, 255, cv2.THRESH_BINARY)

        for idx, (slot_key, (x, y, w, h)) in enumerate(slot_rois.items(), start=1):
            roi = thresh[y:y+h, x:x+w]
            changed_ratio = np.count_nonzero(roi) / float(w * h)
            candidate_occupied = changed_ratio > OCCUPANCY_RATIO

            # Debouncing logic
            if candidate_occupied != confirmed_state[slot_key]:
                streak_counter[slot_key] += 1
                if streak_counter[slot_key] >= DEBOUNCE_FRAMES:
                    confirmed_state[slot_key] = candidate_occupied
                    streak_counter[slot_key] = 0
                    # Sync to Firebase
                    slots_ref.child(slot_key).update({"occupied": candidate_occupied})
                    print(f"[SYNC] Slot A{idx} ({slot_key}) -> occupied={candidate_occupied}")
            else:
                streak_counter[slot_key] = 0

            # Render overlay annotations
            is_full = confirmed_state[slot_key]
            color = (0, 0, 255) if is_full else (0, 220, 0) # Red if full, Green if open
            status_text = f"A{idx}: {'FULL' if is_full else 'OPEN'} ({int(changed_ratio * 100)}%)"

            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
            cv2.putText(
                frame,
                status_text,
                (x, max(y - 8, 15)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                color,
                2
            )

        cv2.imshow("Slot Spotter — Overhead Vision Feed", frame)
        key = cv2.waitKey(1) & 0xFF

        if key == ord("b"):
            baseline_gray = capture_baseline(cap)
            print("[INFO] Re-calibrated empty board baseline.")
        elif key == ord("q"):
            print("[INFO] Shutting down vision service.")
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()

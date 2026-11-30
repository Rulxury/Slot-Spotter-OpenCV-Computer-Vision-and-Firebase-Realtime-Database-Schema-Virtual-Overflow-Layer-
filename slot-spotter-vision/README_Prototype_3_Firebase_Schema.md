# Prototype 3 — Firebase Realtime Database Schema & Virtual Overflow Layer

> **Slot Spotter Cloud Sync** | The low-latency database bridge between computer vision and mobile UI

---

## What Is This?

Prototype 3 defines the **Firebase Realtime Database schema** that acts as the central synchronization layer for the entire Slot Spotter system. It is not a standalone application — it is a *data architecture specification* that describes:

1. The exact JSON structure stored in Firebase Realtime Database under the `zones/` root node.
2. The security rules governing read/write access.
3. The **Virtual Overflow Architecture** (`zone_b_overflow`) that enables automatic mid-journey rerouting when the primary lot reaches full capacity.

Every byte of data flowing between the Python vision backend and the Flutter mobile app passes through this schema.

---

## How It Fits in the System

```
┌─────────────────────┐                           ┌──────────────────────┐
│  Prototype 2        │                           │  Prototype 4         │
│  Python + OpenCV    │                           │  Flutter Android App │
│  (producer)         │                           │  (consumer)          │
└────────┬────────────┘                           └────────┬─────────────┘
         │  writes occupied: true/false                    │  reads slot states
         │  via Firebase Admin SDK                         │  via Firebase Client SDK
         │  (bypasses security rules)                      │  (public read access)
         ▼                                                 ▼
┌──────────────────────────────────────────────────────────────────────┐
│                   Firebase Realtime Database                        │
│                      (Prototype 3 — this spec)                      │
│                                                                      │
│   zones/                                                             │
│   ├── zone_a/          ← 8 physical monitored parking slots         │
│   │   ├── name, lat, lng                                            │
│   │   └── slots/                                                     │
│   │       ├── slot_1  { label, occupied, distance_m }               │
│   │       ├── slot_2  ...                                           │
│   │       └── slot_8  ...                                           │
│   └── zone_b_overflow/ ← Virtual secondary lot (14 spaces)         │
│       ├── name, lat, lng                                            │
│       └── available_count: 14                                       │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Complete Database Schema

The database is rooted under `zones/` and contains two zone nodes:

```json
{
  "zones": {
    "zone_a": {
      "name": "Zone A — Engineering & FT Parking",
      "lat": -0.914521,
      "lng": 100.458214,
      "slots": {
        "slot_1": { "label": "A1", "occupied": false, "distance_m": 10 },
        "slot_2": { "label": "A2", "occupied": false, "distance_m": 20 },
        "slot_3": { "label": "A3", "occupied": false, "distance_m": 30 },
        "slot_4": { "label": "A4", "occupied": false, "distance_m": 40 },
        "slot_5": { "label": "A5", "occupied": false, "distance_m": 50 },
        "slot_6": { "label": "A6", "occupied": false, "distance_m": 60 },
        "slot_7": { "label": "A7", "occupied": false, "distance_m": 70 },
        "slot_8": { "label": "A8", "occupied": false, "distance_m": 80 }
      }
    },
    "zone_b_overflow": {
      "name": "Zone B — Rectorate Overflow Lot",
      "lat": -0.913890,
      "lng": 100.459610,
      "available_count": 14
    }
  }
}
```

---

## Field Specifications

### Zone A — Physical Monitored Lot

| Node Path | Type | Description |
|---|---|---|
| `zones/zone_a/name` | String | Display title: `"Zone A — Engineering & FT Parking"` |
| `zones/zone_a/lat` | Double | GPS latitude of lot entrance (Universitas Andalas) |
| `zones/zone_a/lng` | Double | GPS longitude of lot entrance |
| `zones/zone_a/slots/slot_X/label` | String | Human-readable bay ID matching the tabletop board (`A1` to `A8`) |
| `zones/zone_a/slots/slot_X/occupied` | Boolean | Real-time occupancy state — mutated by `detect_slots.py` |
| `zones/zone_a/slots/slot_X/distance_m` | Integer | Walking distance in meters from this bay to the lecture building entrance (A1 = 10m, A8 = 80m) |

### Zone B — Virtual Overflow Lot

| Node Path | Type | Description |
|---|---|---|
| `zones/zone_b_overflow/name` | String | Display title: `"Zone B — Rectorate Overflow Lot"` |
| `zones/zone_b_overflow/lat` | Double | GPS latitude of secondary lot |
| `zones/zone_b_overflow/lng` | Double | GPS longitude of secondary lot |
| `zones/zone_b_overflow/available_count` | Integer | Simulated available spaces (fixed at `14` for demo) |

---

## Database Security Rules

```json
{
  "rules": {
    ".read": true,
    ".write": false
  }
}
```

### Why These Rules?

| Client | SDK Used | Access |
|---|---|---|
| **Python Backend (Prototype 2)** | Firebase Admin SDK + `serviceAccountKey.json` | Full read/write — Admin SDK **bypasses** all security rules entirely |
| **Flutter App (Prototype 4)** | Firebase Client SDK | **Read-only** — can stream live slot updates but cannot tamper with data |

This setup is intentional for the semifinal demo: judges can see instant data changes without needing to authenticate, while only the vision backend can actually modify slot states.

---

## Virtual Overflow Reroute Logic

The overflow mechanism is the "smart" layer that makes Slot Spotter more than a simple occupancy display. It works as follows:

### Variables

- **S_total** = 8 (total physical slots in Zone A)
- **S_occupied** = count of slots where `occupied == true`
- **S_open** = S_total − S_occupied

### Decision Logic

| Condition | Behavior |
|---|---|
| **S_open > 0** (at least one slot free) | Navigation targets **Zone A** (lat: -0.914521, lng: 100.458214). The Gemini AI layer recommends the optimal open slot with the **shortest walking distance** (`min(distance_m)` where `occupied == false`). |
| **S_open == 0** (Zone A is 8/8 full) | System flags a **capacity breach**. Navigation automatically reroutes to **Zone B Overflow** (lat: -0.913890, lng: 100.459610) and displays 14 available overflow spaces. |

This logic is evaluated on the **client/Gemini side** (Prototype 4), not in the database itself. The database simply holds the raw state; the intelligence lives in the consumer.

---

## How the Schema Gets Populated

The schema is **not** manually created in the Firebase Console. Instead, `detect_slots.py` (Prototype 2) **automatically seeds** the entire structure on startup via the `seed_database_schema()` function. Every time you start the vision backend:

1. It writes (or overwrites) `zones/zone_a` with the lot name, GPS coordinates, and all 8 slots initialized to `occupied: false`.
2. It writes (or overwrites) `zones/zone_b_overflow` with the overflow lot details and `available_count: 14`.

This means you can delete the entire database in the Firebase Console, restart `detect_slots.py`, and the full schema repopulates automatically.

---

## Firebase Project Setup

### 1. Create the Project
- Go to [Firebase Console](https://console.firebase.google.com/)
- Create project: `slot-spotter-demo`
- Region: `asia-southeast1` (Singapore)

### 2. Enable Realtime Database
- Navigate to **Build → Realtime Database**
- Click **Create Database**
- Select `asia-southeast1` region
- Start in **Test Mode**, then update rules to match the security rules above

### 3. Generate Service Account Key
- Go to **Project Settings → Service accounts**
- Click **Generate new private key**
- Save as `serviceAccountKey.json` in the `slot-spotter-vision/` directory

### 4. Verify
- Run `python detect_slots.py`
- Open Firebase Console → **Realtime Database → Data**
- Confirm `zones/zone_a/slots` populates with 8 slot entries
- Confirm `zones/zone_b_overflow` appears with `available_count: 14`
- Place a diecast car on Slot A1 → watch `slot_1/occupied` flip to `true` in real time

---

## Important Notes

- The `distance_m` values are **simulated** — they represent approximate walking distances on the Universitas Andalas campus, scaled to the tabletop demo (A1 = 10m closest to building, A8 = 80m farthest).
- `zone_b_overflow` is **entirely virtual** — there is no camera monitoring it. Its `available_count` stays fixed at 14 for demo purposes. It exists to demonstrate the rerouting logic when Zone A fills up.
- GPS coordinates point to real locations at Universitas Andalas, Padang, Indonesia — allowing the Flutter app to render actual Google Maps navigation during the demo.
- The schema is intentionally **flat** (not deeply nested) to leverage Firebase RTDB's low-latency real-time listeners efficiently.

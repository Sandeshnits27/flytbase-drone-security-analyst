import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "flytbase_analyst.db"

app = Flask(__name__)
db_lock = threading.Lock()


SAMPLE_FRAMES = [
    {"frame": 1, "time": "00:01", "location": "main gate", "altitude_m": 28,
     "description": "A person stands alone beside the gate, repeatedly looking around.",
     "objects": ["person"], "vehicle": None, "activity": "loitering"},
    {"frame": 2, "time": "00:03", "location": "main gate", "altitude_m": 27,
     "description": "The same person remains near the main gate and checks the street.",
     "objects": ["person"], "vehicle": None, "activity": "loitering"},
    {"frame": 3, "time": "00:07", "location": "driveway", "altitude_m": 31,
     "description": "A blue Ford F150 enters the driveway slowly.",
     "objects": ["person", "car"], "vehicle": {"make": "Ford", "model": "F150", "color": "blue"},
     "activity": "vehicle entering"},
    {"frame": 4, "time": "00:08", "location": "garage", "altitude_m": 18,
     "description": "The blue Ford F150 stops inside the garage.",
     "objects": ["car"], "vehicle": {"make": "Ford", "model": "F150", "color": "blue"},
     "activity": "vehicle parked"},
    {"frame": 5, "time": "06:42", "location": "back fence", "altitude_m": 32,
     "description": "A delivery van waits outside the back fence.",
     "objects": ["van"], "vehicle": {"make": "unknown", "model": "delivery van", "color": "white"},
     "activity": "vehicle stationary"},
    {"frame": 6, "time": "12:00", "location": "garage", "altitude_m": 24,
     "description": "Blue Ford F150 spotted again in the garage.",
     "objects": ["car"], "vehicle": {"make": "Ford", "model": "F150", "color": "blue"},
     "activity": "vehicle parked"},
    {"frame": 7, "time": "12:05", "location": "main gate", "altitude_m": 30,
     "description": "A courier walks through the open main gate.",
     "objects": ["person"], "vehicle": None, "activity": "person entering"},
    {"frame": 8, "time": "18:20", "location": "pool", "altitude_m": 11,
     "description": "A person is close to the pool edge and the drone is operating below its configured monitoring altitude.",
     "objects": ["person"], "vehicle": None, "activity": "poolside proximity"},
]


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db_lock:
        conn = get_db()
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS frames (
                id INTEGER PRIMARY KEY,
                frame INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                location TEXT NOT NULL,
                altitude_m REAL NOT NULL,
                description TEXT NOT NULL,
                objects TEXT NOT NULL,
                activity TEXT,
                vehicle_make TEXT,
                vehicle_model TEXT,
                vehicle_color TEXT
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY,
                frame_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                summary TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                location TEXT NOT NULL,
                severity TEXT NOT NULL,
                FOREIGN KEY(frame_id) REFERENCES frames(id)
            );
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY,
                frame_id INTEGER NOT NULL,
                alert_type TEXT NOT NULL,
                message TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                location TEXT NOT NULL,
                severity TEXT NOT NULL,
                acknowledged INTEGER DEFAULT 0,
                FOREIGN KEY(frame_id) REFERENCES frames(id)
            );
            """
        )
        conn.commit()
        conn.close()


def reset_and_analyze(frames=None):
    frames = frames if frames is not None else SAMPLE_FRAMES
    init_db()
    with db_lock:
        conn = get_db()
        conn.executescript("DELETE FROM alerts; DELETE FROM events; DELETE FROM frames;")
        conn.commit()

        person_tracks = {}
        vehicle_history = {}

        for frame in frames:
            cursor = conn.execute(
                """INSERT INTO frames
                   (frame, timestamp, location, altitude_m, description, objects, activity,
                    vehicle_make, vehicle_model, vehicle_color)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    frame["frame"], frame["time"], frame["location"], frame["altitude_m"],
                    frame["description"], ",".join(frame["objects"]), frame.get("activity"),
                    (frame.get("vehicle") or {}).get("make"),
                    (frame.get("vehicle") or {}).get("model"),
                    (frame.get("vehicle") or {}).get("color"),
                ),
            )
            frame_id = cursor.lastrowid

            vehicle = frame.get("vehicle")
            if vehicle:
                key = f"{vehicle.get('color', '')} {vehicle.get('make', '')} {vehicle.get('model', '')}".strip()
                vehicle_history.setdefault(key, []).append(frame)
                conn.execute(
                    "INSERT INTO events (frame_id,event_type,summary,timestamp,location,severity) VALUES (?,?,?,?,?,?)",
                    (frame_id, "vehicle", f"{key.title()} spotted at {frame['location']}, {frame['time']}.",
                     frame["time"], frame["location"], "info"),
                )

            if "person" in frame["objects"]:
                track = person_tracks.setdefault(frame["location"], [])
                track.append(frame)

            conn.execute(
                "INSERT INTO events (frame_id,event_type,summary,timestamp,location,severity) VALUES (?,?,?,?,?,?)",
                (frame_id, "observation", frame["description"], frame["time"],
                 frame["location"], "info"),
            )

            # Loitering: a person remains at the same location across 2+ frames.
            if "person" in frame["objects"]:
                track = person_tracks.get(frame["location"], [])
                if len(track) >= 2 and frame["activity"] == "loitering":
                    conn.execute(
                        "INSERT INTO alerts (frame_id,alert_type,message,timestamp,location,severity) VALUES (?,?,?,?,?,?)",
                        (frame_id, "person_loitering",
                         f"Person loitering at {frame['location']} since {track[0]['time']}.",
                         frame["time"], frame["location"], "high"),
                    )

            # Nighttime safety: vehicle activity between 22:00 and 06:00.
            hour, minute = (int(part) for part in frame["time"].split(":"))
            night_hours = hour >= 22 or hour < 6 or (hour == 6 and minute == 0)
            if vehicle and night_hours:
                conn.execute(
                    "INSERT INTO alerts (frame_id,alert_type,message,timestamp,location,severity) VALUES (?,?,?,?,?,?)",
                    (frame_id, "night_vehicle",
                     f"{vehicle.get('color', '').title()} {vehicle.get('make', '')} {vehicle.get('model', '')} active at {frame['location']} during night hours.",
                     frame["time"], frame["location"], "medium"),
                )

            # Safety rule: low-altitude drone plus people near a hazard.
            if frame["altitude_m"] < 15 and "person" in frame["objects"]:
                conn.execute(
                    "INSERT INTO alerts (frame_id,alert_type,message,timestamp,location,severity) VALUES (?,?,?,?,?,?)",
                    (frame_id, "low_altitude_person",
                     f"Drone at {frame['altitude_m']} m while a person is near {frame['location']}.",
                     frame["time"], frame["location"], "critical"),
                )

        conn.commit()
        conn.close()


def row_to_dict(row):
    return {key: row[key] for key in row.keys()}


@app.route("/")
def dashboard():
    return render_template("index.html")


@app.route("/api/dashboard")
def dashboard_data():
    conn = get_db()
    frames = [row_to_dict(r) for r in conn.execute(
        "SELECT * FROM frames ORDER BY frame"
    ).fetchall()]
    alerts = [row_to_dict(r) for r in conn.execute(
        "SELECT * FROM alerts ORDER BY id"
    ).fetchall()]
    events = [row_to_dict(r) for r in conn.execute(
        "SELECT * FROM events ORDER BY id"
    ).fetchall()]
    conn.close()
    summary = generate_summary(frames)
    return jsonify({"frames": frames, "alerts": alerts, "events": events, "summary": summary})


@app.route("/api/analyze", methods=["POST"])
def analyze():
    payload = request.get_json(silent=True) or {}
    frames = payload.get("frames")
    if frames is not None:
        reset_and_analyze(frames)
    else:
        reset_and_analyze()
    return dashboard_data()


@app.route("/api/query")
def query_index():
    query = request.args.get("q", "").strip().lower()
    start = request.args.get("start")
    end = request.args.get("end")
    conn = get_db()
    sql = "SELECT * FROM frames WHERE 1=1"
    params = []
    if query:
        sql += " AND (lower(description) LIKE ? OR lower(objects) LIKE ? OR lower(location) LIKE ? OR lower(vehicle_make) LIKE ? OR lower(vehicle_model) LIKE ? OR lower(vehicle_color) LIKE ?)"
        term = f"%{query}%"
        params.extend([term] * 6)
    if start:
        sql += " AND timestamp >= ?"
        params.append(start)
    if end:
        sql += " AND timestamp <= ?"
        params.append(end)
    sql += " ORDER BY frame"
    frames = [row_to_dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return jsonify({"count": len(frames), "frames": frames})


def generate_summary(frames):
    if not frames:
        return "No video frames were available for analysis."
    vehicles = []
    people = sum(1 for frame in frames if "person" in frame["objects"].split(","))
    locations = sorted(set(frame["location"] for frame in frames))
    for frame in frames:
        if frame["vehicle_make"]:
            label = " ".join(filter(None, [
                frame["vehicle_color"], frame["vehicle_make"], frame["vehicle_model"]
            ]))
            if label not in vehicles:
                vehicles.append(label)
    vehicle_text = f" Vehicles identified: {', '.join(vehicles)}." if vehicles else ""
    return (
        f"Across {len(frames)} frames, {people} person observations were recorded"
        f" across {', '.join(locations)}.{vehicle_text}"
    )


@app.route("/api/ask", methods=["POST"])
def ask():
    question = (request.get_json(silent=True) or {}).get("question", "").strip().lower()
    conn = get_db()
    frames = [row_to_dict(r) for r in conn.execute("SELECT * FROM frames ORDER BY frame").fetchall()]
    alerts = [row_to_dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY id").fetchall()]
    conn.close()

    if not question:
        answer = "Ask about objects, truck events, people, locations, or alerts."
    elif "object" in question or "what" in question:
        objects = sorted({
            obj.strip()
            for frame in frames
            for obj in frame["objects"].split(",")
            if obj.strip()
        })
        answer = "The indexed frames contain: " + ", ".join(objects) + "."
    elif "truck" in question or "vehicle" in question:
        matches = [
            f"{r['timestamp']} at {r['location']}"
            for r in frames
            if r["vehicle_make"] or r["vehicle_model"]
        ]
        answer = "Vehicle observations occurred at " + ", ".join(matches) + "." if matches else "No vehicle observations were indexed."
    elif "person" in question or "people" in question:
        matches = [f"{r['timestamp']} at {r['location']}" for r in frames if "person" in r["objects"]]
        answer = "Person observations: " + ", ".join(matches) + "." if matches else "No person observations were indexed."
    elif "alert" in question:
        answer = (
            "Alerts: " + " ".join(r["message"] for r in alerts) + "."
            if alerts else "No alerts were raised."
        )
    else:
        answer = "I found " + str(len(frames)) + " indexed frames. Try asking about objects, vehicles, people, locations, or alerts."
    return jsonify({"answer": answer})


@app.route("/api/alerts/<int:alert_id>/acknowledge", methods=["POST"])
def acknowledge_alert(alert_id):
    conn = get_db()
    conn.execute("UPDATE alerts SET acknowledged = 1 WHERE id = ?", (alert_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


init_db()
reset_and_analyze()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(__import__("os").environ.get("PORT", "5000")), debug=False)

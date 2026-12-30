import csv
import io
import json
import random
import uuid
from datetime import datetime, timezone
from google.cloud import storage

BUCKET_NAME = "ride-intel-lake"
ZONES = [
    "Zone_1_Central",
    "Zone_2_TechPark",
    "Zone_3_Airport",
    "Zone_4_Station",
    "Zone_5_Suburb",
]

def get_gcs_bucket():
    # Uses your `gcloud auth application-default login` automatically
    client = storage.Client(project="ride-intel-platform")
    return client.bucket(BUCKET_NAME)

def generate_ride_events(batch_ts: str, n: int = 50):
    events = []
    for _ in range(n):
        zone = random.choices(ZONES, weights=[20, 20, 40, 10, 10])[0]
        is_airport_spike = zone == "Zone_3_Airport"
        status = random.choices(
            ["completed", "cancelled", "requested"],
            weights=[35, 55, 10] if is_airport_spike else [75, 15, 10],
        )[0]
        fare = round(random.uniform(80, 450), 2)
        # Inject ~4% bad data to test Silver quarantine later
        if random.random() < 0.04:
            fare = -50.0

        events.append({
            "ride_id": str(uuid.uuid4())[:8],
            "zone_id": zone,
            "status": status,
            "fare_amount": fare,
            "wait_time_sec": random.randint(240, 600) if is_airport_spike else random.randint(60, 240),
            "event_ts": batch_ts,
        })
    return "\n".join(json.dumps(e) for e in events)

def generate_driver_telemetry_csv(batch_ts: str):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["zone_id", "active_drivers", "idle_drivers", "event_ts"])
    for zone in ZONES:
        active = random.randint(2, 4) if zone == "Zone_3_Airport" else random.randint(15, 35)
        idle = random.randint(0, 1) if zone == "Zone_3_Airport" else random.randint(4, 12)
        writer.writerow([zone, active, idle, batch_ts])
    return output.getvalue()

def generate_weather_payload(batch_ts: str):
    return json.dumps([
        {
            "zone_id": z,
            "condition": "HEAVY_RAIN" if z == "Zone_3_Airport" else "CLEAR",
            "rainfall_mm": 18.5 if z == "Zone_3_Airport" else 0.0,
            "event_ts": batch_ts,
        }
        for z in ZONES
    ])

def upload_batch():
    bucket = get_gcs_bucket()
    now = datetime.now(timezone.utc)
    batch_ts = now.isoformat()
    date_part = now.strftime("year=%Y/month=%m/day=%d")
    ts_slug = now.strftime("%H%M%S")

    uploads = [
        (f"raw/ride_events/{date_part}/rides_{ts_slug}.jsonl", generate_ride_events(batch_ts), "application/json"),
        (f"raw/driver_telemetry/{date_part}/drivers_{ts_slug}.csv", generate_driver_telemetry_csv(batch_ts), "text/csv"),
        (f"raw/external_weather/{date_part}/weather_{ts_slug}.json", generate_weather_payload(batch_ts), "application/json"),
    ]

    for path, content, content_type in uploads:
        blob = bucket.blob(path)
        blob.upload_from_string(content, content_type=content_type)
        print(f"Uploaded -> gs://{BUCKET_NAME}/{path}")

if __name__ == "__main__":
    upload_batch()
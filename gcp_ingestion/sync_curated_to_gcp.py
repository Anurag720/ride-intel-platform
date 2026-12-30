import os
from dotenv import load_dotenv
from google.cloud import storage
from databricks.sdk import WorkspaceClient

load_dotenv()

BUCKET_NAME = "ride-intel-lake"
CURATED_VOL = "/Volumes/ride_intel/bronze/landing_volume/curated/silver"

def sync_table(dbx, bucket, table_name):
    src_dir = f"{CURATED_VOL}/{table_name}"
    for entry in dbx.files.list_directory_contents(src_dir):
        if entry.is_directory or not entry.name.endswith(".parquet"):
            continue
        resp = dbx.files.download(entry.path)
        data = resp.contents.read()
        gcs_path = f"curated/silver/{table_name}/{entry.name}"
        blob = bucket.blob(gcs_path)
        blob.upload_from_string(data, content_type="application/octet-stream")
        print(f"Exported -> gs://{BUCKET_NAME}/{gcs_path}")

def main():
    dbx = WorkspaceClient(
        host=os.getenv("DATABRICKS_HOST"),
        token=os.getenv("DATABRICKS_TOKEN"),
    )
    gcs = storage.Client(project="ride-intel-platform")
    bucket = gcs.bucket(BUCKET_NAME)

    for tbl in ["ride_events", "driver_telemetry", "external_weather"]:
        sync_table(dbx, bucket, tbl)

if __name__ == "__main__":
    main()
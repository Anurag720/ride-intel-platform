import io
import os
from dotenv import load_dotenv
from google.cloud import storage
from databricks.sdk import WorkspaceClient

load_dotenv()

BUCKET_NAME = "ride-intel-lake"
VOLUME_BASE = "/Volumes/ride_intel/bronze/landing_volume"

def sync_raw_to_volume():
    gcs = storage.Client(project="ride-intel-platform")
    bucket = gcs.bucket(BUCKET_NAME)
    dbx = WorkspaceClient(
        host=os.getenv("DATABRICKS_HOST"),
        token=os.getenv("DATABRICKS_TOKEN"),
    )

    blobs = list(bucket.list_blobs(prefix="raw/"))
    if not blobs:
        print("No files found in gs://ride-intel-lake/raw/")
        return

    for blob in blobs:
        if blob.name.endswith("/"):
            continue
        data = blob.download_as_bytes()
        target_path = f"{VOLUME_BASE}/{blob.name}"
        dbx.files.upload(target_path, io.BytesIO(data), overwrite=True)
        print(f"Synced -> {target_path}")

if __name__ == "__main__":
    sync_raw_to_volume()
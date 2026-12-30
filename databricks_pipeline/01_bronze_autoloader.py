from pyspark.sql import functions as F

BUCKET = "ride-intel-lake"
CHECKPOINT_BASE = "/Volumes/ride_intel/bronze/landing_volume/checkpoints"

def ingest_source(name: str, fmt: str, target_table: str, extra_opts: dict = None):
    reader = (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", fmt)
        .option("cloudFiles.schemaLocation", f"{CHECKPOINT_BASE}/{name}_schema")
        .option("cloudFiles.inferColumnTypes", "true")
    )
    if extra_opts:
        for k, v in extra_opts.items():
            reader = reader.option(k, v)

    df = (
        reader.load(f"gs://{BUCKET}/raw/{name}/")
        .withColumn("ingested_at", F.current_timestamp())
        .withColumn("source_file", F.col("_metadata.file_path"))
    )

    (
        df.writeStream.format("delta")
        .option("checkpointLocation", f"{CHECKPOINT_BASE}/{name}_ckpt")
        .outputMode("append")
        .trigger(availableNow=True)
        .toTable(target_table)
    )

ingest_source("ride_events", "json", "ride_intel.bronze.ride_events")
ingest_source("driver_telemetry", "csv", "ride_intel.bronze.driver_telemetry", {"header": "true"})
ingest_source("external_weather", "json", "ride_intel.bronze.external_weather", {"multiLine": "true"})

print("Bronze ingestion complete.")
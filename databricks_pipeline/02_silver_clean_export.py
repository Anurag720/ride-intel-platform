from pyspark.sql import functions as F

CURATED_VOL = "/Volumes/ride_intel/bronze/landing_volume/curated/silver"

# 1. Clean Ride Events & Split Good vs Quarantine
raw_rides = spark.read.table("ride_intel.bronze.ride_events")

typed_rides = (
    raw_rides
    .dropDuplicates(["ride_id"])
    .withColumn("event_ts", F.to_timestamp("event_ts"))
    .withColumn("fare_amount", F.col("fare_amount").cast("double"))
    .withColumn("wait_time_sec", F.col("wait_time_sec").cast("int"))
)

good_rides = typed_rides.filter((F.col("fare_amount") >= 0) & F.col("zone_id").isNotNull())
bad_rides = typed_rides.filter((F.col("fare_amount") < 0) | F.col("zone_id").isNull())

# Save to Unity Catalog Delta Tables
good_rides.write.mode("overwrite").saveAsTable("ride_intel.silver.ride_events")
bad_rides.write.mode("overwrite").saveAsTable("ride_intel.silver.ride_events_quarantine")

# Stage clean Parquet in Volume for sync back to GCP
good_rides.write.mode("overwrite").parquet(f"{CURATED_VOL}/ride_events/")

# 2. Clean Driver Telemetry
drivers = (
    spark.read.table("ride_intel.bronze.driver_telemetry")
    .withColumn("active_drivers", F.col("active_drivers").cast("int"))
    .withColumn("idle_drivers", F.col("idle_drivers").cast("int"))
    .withColumn("event_ts", F.to_timestamp("event_ts"))
)
drivers.write.mode("overwrite").saveAsTable("ride_intel.silver.driver_telemetry")
drivers.write.mode("overwrite").parquet(f"{CURATED_VOL}/driver_telemetry/")

# 3. Clean External Weather
weather = (
    spark.read.table("ride_intel.bronze.external_weather")
    .withColumn("rainfall_mm", F.col("rainfall_mm").cast("double"))
    .withColumn("event_ts", F.to_timestamp("event_ts"))
)
weather.write.mode("overwrite").saveAsTable("ride_intel.silver.external_weather")
weather.write.mode("overwrite").parquet(f"{CURATED_VOL}/external_weather/")

print(f"Silver complete! Good rides: {good_rides.count()} | Quarantined bad rides: {bad_rides.count()}")
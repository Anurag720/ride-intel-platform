-- 1. Build 5-minute Zone Health Metrics
CREATE OR REPLACE TABLE ride_intel.gold.zone_metrics AS
WITH ride_agg AS (
    SELECT
        zone_id,
        COUNT(*) AS total_rides,
        SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled_rides,
        ROUND(AVG(wait_time_sec), 1) AS avg_wait_sec,
        ROUND(AVG(fare_amount), 2) AS avg_fare
    FROM ride_intel.silver.ride_events
    GROUP BY zone_id
),
latest_drivers AS (
    SELECT
        zone_id,
        MAX(active_drivers) AS active_drivers,
        MAX(idle_drivers) AS idle_drivers
    FROM ride_intel.silver.driver_telemetry
    GROUP BY zone_id
),
latest_weather AS (
    SELECT
        zone_id,
        MAX(condition) AS weather_condition,
        MAX(rainfall_mm) AS rainfall_mm
    FROM ride_intel.silver.external_weather
    GROUP BY zone_id
)
SELECT
    r.zone_id,
    r.total_rides,
    r.cancelled_rides,
    ROUND((r.cancelled_rides * 100.0) / NULLIF(r.total_rides, 0), 1) AS cancellation_rate_pct,
    r.avg_wait_sec,
    r.avg_fare,
    d.active_drivers,
    d.idle_drivers,
    w.weather_condition,
    w.rainfall_mm,
    CURRENT_TIMESTAMP() AS computed_at
FROM ride_agg r
LEFT JOIN latest_drivers d ON r.zone_id = d.zone_id
LEFT JOIN latest_weather w ON r.zone_id = w.zone_id;

-- 2. Build Anomaly Alert Rules Table (Triggers the AI Agent)
CREATE OR REPLACE TABLE ride_intel.gold.anomaly_alerts AS
SELECT
    zone_id,
    cancellation_rate_pct,
    active_drivers,
    avg_wait_sec,
    weather_condition,
    rainfall_mm,
    CASE
        WHEN cancellation_rate_pct >= 35 AND active_drivers <= 5 THEN 'CRITICAL_SUPPLY_CRUNCH'
        WHEN cancellation_rate_pct >= 35 THEN 'HIGH_CANCELLATION_SPIKE'
        WHEN avg_wait_sec >= 300 THEN 'LONG_WAIT_TIME'
        ELSE 'NORMAL'
    END AS alert_type,
    computed_at
FROM ride_intel.gold.zone_metrics
WHERE cancellation_rate_pct >= 35
   OR active_drivers <= 5
   OR avg_wait_sec >= 300;
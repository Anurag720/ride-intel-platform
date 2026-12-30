# Ride-Intel AI Operations Platform

An end-to-end, production-style **multi-cloud Data Engineering & AI Agent platform** modeled on ride-hailing operations (like Uber/Rapido). It ingests multi-format telemetry into **Google Cloud Platform (GCP)**, processes it through a governed **Databricks Unity Catalog Medallion Lakehouse**, dual-stores cleaned Parquet back in GCP, diagnoses zone anomalies with a tool-calling **AI Agent + MLflow Tracing**, and serves alerts in a human-in-the-loop **Streamlit Operator Console**.

---

## Architecture Flow

```text
Multi-Format Simulator (JSONL, CSV, JSON)
        │
        ▼
Google Cloud Storage (gs://ride-intel-lake/raw/)
        │  [sync_to_databricks.py via gcloud ADC + Databricks Files API]
        ▼
Databricks Unity Catalog Volume (/Volumes/ride_intel/bronze/landing_volume/raw/)
        │  [01_bronze_autoloader.py — Auto Loader (cloudFiles)]
        ▼
Bronze Layer (ride_intel.bronze.*)
        │  [02_silver_clean_export.py — Dedupe, Type Cast & Quality Split]
        ├──► Silver Good Data (ride_intel.silver.*) ──► Parquet Export ──► gs://ride-intel-lake/curated/silver/
        └──► Quarantine Table (ride_intel.silver.ride_events_quarantine)
        │
        ▼  [03_gold_anomalies.sql — Aggregations & Rule Engine]
Gold Layer (zone_metrics & anomaly_alerts)
        │
        ▼  [ai_agent/agent.py + Unity Catalog Tool get_zone_context()]
AI Agent (Llama 3.3 70B Instruct + MLflow Tracing)
        │  Writes structured Alert + Root Cause + Action Plan
        ▼
ride_intel.gold.ai_agent_recommendations
        │
        ▼  [app/app.py — Streamlit]
Operator Console (Live KPIs + Approve / Dismiss Feedback Loop)
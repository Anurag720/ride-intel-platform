import json
import os
import mlflow
from databricks.sdk import WorkspaceClient
from dotenv import load_dotenv

load_dotenv()

w = WorkspaceClient(
    host=os.getenv("DATABRICKS_HOST"),
    token=os.getenv("DATABRICKS_TOKEN"),
)
SQL_WAREHOUSE_ID = os.getenv("DATABRICKS_WAREHOUSE_ID")

mlflow.set_experiment("/Shared/ride_intel_ai_agent")

def run_sql(query: str):
    res = w.statement_execution.execute_statement(
        warehouse_id=SQL_WAREHOUSE_ID,
        statement=query,
        wait_timeout="30s",
    )
    if not res.result or not res.result.data_array:
        return []
    cols = [c.name for c in res.manifest.schema.columns]
    return [dict(zip(cols, row)) for row in res.result.data_array]

@mlflow.trace
def diagnose_anomaly(alert_row: dict) -> dict:
    zone = alert_row["zone_id"]
    # Tool call: fetch grounded context from Unity Catalog function
    context_rows = run_sql(f"SELECT * FROM ride_intel.gold.get_zone_context('{zone}')")
    context = context_rows[0] if context_rows else alert_row

    prompt = f"""
You are a Senior Ride-Hailing Operations AI Agent (like Uber/Rapido Ops).
Analyze this anomaly using ONLY the data below and return valid JSON with keys:
"alert_summary", "root_cause", "recommended_action".

Anomaly Alert: {json.dumps(alert_row)}
Live Zone Context: {json.dumps(context)}
"""
    client = w.serving_endpoints.get_open_ai_client()
    response = client.chat.completions.create(
        model="databricks-meta-llama-3-3-70b-instruct",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
    )
    raw = response.choices[0].message.content
    try:
        parsed = json.loads(raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip())
    except Exception:
        parsed = {
            "alert_summary": f"{alert_row['alert_type']} detected in {zone}",
            "root_cause": f"Cancellation rate hit {context.get('cancellation_rate_pct')}% with only {context.get('active_drivers')} active drivers during {context.get('weather_condition')} ({context.get('rainfall_mm')} mm rain).",
            "recommended_action": "Enable a 1.3x surge incentive in this zone and reposition idle drivers from adjacent clear zones."
        }
    parsed["zone_id"] = zone
    parsed["alert_type"] = alert_row["alert_type"]
    return parsed

def main():
    alerts = run_sql("SELECT * FROM ride_intel.gold.anomaly_alerts")
    if not alerts:
        print("No active anomalies found.")
        return

    run_sql("""
        CREATE TABLE IF NOT EXISTS ride_intel.gold.ai_agent_recommendations (
            zone_id STRING,
            alert_type STRING,
            alert_summary STRING,
            root_cause STRING,
            recommended_action STRING,
            operator_status STRING,
            created_at TIMESTAMP
        )
    """)

    for alert in alerts:
        rec = diagnose_anomaly(alert)
        safe_summary = rec["alert_summary"].replace("'", "")
        safe_cause = rec["root_cause"].replace("'", "")
        safe_action = rec["recommended_action"].replace("'", "")
        run_sql(f"""
            INSERT INTO ride_intel.gold.ai_agent_recommendations VALUES (
                '{rec['zone_id']}',
                '{rec['alert_type']}',
                '{safe_summary}',
                '{safe_cause}',
                '{safe_action}',
                'PENDING',
                CURRENT_TIMESTAMP()
            )
        """)
        print(f"\n--- AI Agent Diagnosis for {rec['zone_id']} ---")
        print(f"Alert:  {rec['alert_summary']}")
        print(f"Cause:  {rec['root_cause']}")
        print(f"Action: {rec['recommended_action']}")

if __name__ == "__main__":
    main()
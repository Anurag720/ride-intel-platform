import os
import pandas as pd
import streamlit as st
from databricks.sdk import WorkspaceClient
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="Ride-Intel Ops Console", layout="wide")
st.title("🚗 Ride-Intel AI Operations Console")

w = WorkspaceClient(
    host=os.getenv("DATABRICKS_HOST"),
    token=os.getenv("DATABRICKS_TOKEN"),
)
WAREHOUSE_ID = os.getenv("DATABRICKS_WAREHOUSE_ID")

def query_df(sql: str) -> pd.DataFrame:
    res = w.statement_execution.execute_statement(
        warehouse_id=WAREHOUSE_ID,
        statement=sql,
        wait_timeout="30s",
    )
    if not res.result or not res.result.data_array:
        return pd.DataFrame()
    cols = [c.name for c in res.manifest.schema.columns]
    return pd.DataFrame(res.result.data_array, columns=cols)

def run_exec(sql: str):
    w.statement_execution.execute_statement(
        warehouse_id=WAREHOUSE_ID,
        statement=sql,
        wait_timeout="30s",
    )

# Load live tables from Databricks Gold & Silver
metrics = query_df("SELECT * FROM ride_intel.gold.zone_metrics ORDER BY cancellation_rate_pct DESC")
quarantine = query_df("SELECT COUNT(*) AS bad_rows FROM ride_intel.silver.ride_events_quarantine")
recs = query_df("SELECT * FROM ride_intel.gold.ai_agent_recommendations ORDER BY created_at DESC LIMIT 10")

# Top KPI Row
c1, c2, c3 = st.columns(3)
c1.metric("Monitored Zones", len(metrics))
c2.metric("Quarantined Bad Records", int(quarantine["bad_rows"].iloc[0]) if not quarantine.empty else 0)
c3.metric("Active AI Alerts", len(recs[recs["operator_status"] == "PENDING"]) if not recs.empty else 0)

st.divider()

# Zone Health Chart & Table
st.subheader("Live Zone Metrics")
if not metrics.empty:
    metrics["cancellation_rate_pct"] = pd.to_numeric(metrics["cancellation_rate_pct"])
    st.bar_chart(metrics.set_index("zone_id")["cancellation_rate_pct"])
    st.dataframe(metrics, use_container_width=True)

st.divider()

# AI Agent Alert Feed with Human-in-the-Loop Buttons
st.subheader("AI Agent Alerts & Suggested Actions")
if recs.empty:
    st.success("All zones are operating normally. No AI alerts pending.")
else:
    for idx, row in recs.iterrows():
        with st.container(border=True):
            st.markdown(f"**{row['zone_id']} — `{row['alert_type']}`** *(Status: {row['operator_status']})*")
            st.write(f"**Alert:** {row['alert_summary']}")
            st.write(f"**Root Cause:** {row['root_cause']}")
            st.info(f"**Recommended Action:** {row['recommended_action']}")

            if row["operator_status"] == "PENDING":
                b1, b2, _ = st.columns([1, 1, 5])
                if b1.button("Approve Action", key=f"app_{idx}"):
                    run_exec(
                        f"UPDATE ride_intel.gold.ai_agent_recommendations "
                        f"SET operator_status = 'APPROVED' "
                        f"WHERE zone_id = '{row['zone_id']}' AND operator_status = 'PENDING'"
                    )
                    st.rerun()
                if b2.button("Dismiss", key=f"dis_{idx}"):
                    run_exec(
                        f"UPDATE ride_intel.gold.ai_agent_recommendations "
                        f"SET operator_status = 'DISMISSED' "
                        f"WHERE zone_id = '{row['zone_id']}' AND operator_status = 'PENDING'"
                    )
                    st.rerun()
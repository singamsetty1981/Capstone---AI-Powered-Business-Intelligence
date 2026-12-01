"""Streamlit frontend for the InsightForge FastAPI backend."""

from __future__ import annotations

import os
from pathlib import Path

import httpx
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

st.set_page_config(page_title="InsightForge | Business Intelligence", page_icon="📊", layout="wide")
st.title("📊 InsightForge")
st.caption("Explore sales performance and ask questions grounded in the data.")

with st.sidebar:
    st.header("Explore the data")
    api_url = st.text_input(
        "FastAPI backend URL", value=os.getenv("INSIGHTFORGE_API_URL", "http://127.0.0.1:8000")
    ).rstrip("/")

try:
    filter_response = httpx.get(f"{api_url}/filters", timeout=10)
    filter_response.raise_for_status()
    available = filter_response.json()
except (httpx.HTTPError, ValueError) as exc:
    st.error(f"Could not reach the InsightForge API at {api_url}: {exc}")
    st.code(".venv/bin/uvicorn api:app --reload", language="bash")
    st.stop()

start = pd.Timestamp(available["start_date"]).date()
end = pd.Timestamp(available["end_date"]).date()
with st.sidebar:
    date_range = st.date_input(
        "Order date range", value=(start, end), min_value=start, max_value=end,
    )
    selected_regions = st.multiselect("Regions", available["regions"], default=available["regions"])
    selected_products = st.multiselect("Products", available["products"], default=available["products"])

if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = date_range
else:
    start = end = date_range
params: list[tuple[str, str]] = [("start_date", start.isoformat()), ("end_date", end.isoformat())]
params.extend(("regions", value) for value in (selected_regions or [""]))
params.extend(("products", value) for value in (selected_products or [""]))

try:
    dashboard_response = httpx.get(f"{api_url}/dashboard", params=params, timeout=10)
    dashboard_response.raise_for_status()
    dashboard = dashboard_response.json()
except (httpx.HTTPError, ValueError) as exc:
    st.error(f"Could not load dashboard data from the FastAPI backend: {exc}")
    st.stop()

if dashboard["empty"]:
    st.info("No sales match these filters. Adjust the date range, regions, or products.")
else:
    metrics = dashboard["metrics"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Revenue", f"${metrics['revenue']:,.2f}")
    c2.metric("Orders", f"{metrics['orders']:,}")
    c3.metric("Average order", f"${metrics['average_order']:,.2f}")
    c4.metric("Median order", f"${metrics['median_order']:,.2f}")

    charts = dashboard["charts"]
    left, right = st.columns(2)
    with left:
        st.subheader("Revenue over time")
        st.line_chart(pd.DataFrame(charts["monthly"]).set_index("label"))
        st.subheader("Revenue by product")
        st.bar_chart(pd.DataFrame(charts["product"]).set_index("label"))
        st.subheader("Revenue by customer age group")
        st.bar_chart(pd.DataFrame(charts["age_group"]).set_index("label"))
    with right:
        st.subheader("Revenue by region")
        st.bar_chart(pd.DataFrame(charts["region"]).set_index("label"))
        st.subheader("Revenue by customer gender")
        st.bar_chart(pd.DataFrame(charts["gender"]).set_index("label"))

st.divider()
st.subheader("Ask InsightForge")
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask about trends, products, regions, or customers")
if question:
    st.session_state.chat_history.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    request_body = {
        "question": question,
        "history": st.session_state.chat_history[:-1][-10:],
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "regions": selected_regions,
        "products": selected_products,
    }
    with st.chat_message("assistant"):
        with st.spinner("Analyzing the filtered sales data…"):
            try:
                response = httpx.post(f"{api_url}/chat", json=request_body, timeout=90)
                response.raise_for_status()
                answer = response.json()["answer"]
            except httpx.HTTPStatusError as exc:
                try:
                    detail = exc.response.json().get("detail", "The backend rejected the request.")
                except ValueError:
                    detail = "The backend rejected the request."
                answer = f"I couldn't generate an answer: {detail}"
            except (httpx.HTTPError, ValueError) as exc:
                answer = f"I couldn't reach the AI backend: {exc}"
        st.markdown(answer)
    st.session_state.chat_history.append({"role": "assistant", "content": answer})

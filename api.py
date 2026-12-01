"""FastAPI backend for InsightForge dashboard and assistant requests."""

from __future__ import annotations

import logging
import os
from datetime import date
from functools import lru_cache
from typing import Literal

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, model_validator

from insightforge import SalesRetriever, answer_question, load_sales, summarize

logger = logging.getLogger(__name__)
app = FastAPI(
    title="InsightForge API",
    description="Business intelligence metrics and RAG-backed sales question answering.",
    version="1.0.0",
)


@lru_cache(maxsize=1)
def get_sales() -> pd.DataFrame:
    return load_sales()


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class FilterSelection(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    regions: list[str] | None = None
    products: list[str] | None = None

    @model_validator(mode="after")
    def validate_date_order(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("start_date must be on or before end_date")
        return self


class ChatRequest(FilterSelection):
    question: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)


def filtered_sales(
    start_date: date | None = None,
    end_date: date | None = None,
    regions: list[str] | None = None,
    products: list[str] | None = None,
) -> pd.DataFrame:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")
    df = get_sales()
    if start_date:
        df = df[df["order_date"].dt.date >= start_date]
    if end_date:
        df = df[df["order_date"].dt.date <= end_date]
    if regions is not None:
        df = df[df["region"].isin(regions)]
    if products is not None:
        df = df[df["product"].isin(products)]
    return df.copy()


def build_dashboard(df: pd.DataFrame) -> dict:
    if df.empty:
        return {
            "empty": True,
            "metrics": {"revenue": 0.0, "orders": 0, "average_order": 0.0, "median_order": 0.0},
            "charts": {"monthly": [], "product": [], "region": [], "age_group": [], "gender": []},
            "summary": summarize(df),
        }

    return {
        "empty": False,
        "metrics": {
            "revenue": float(df["revenue"].sum()),
            "orders": int(len(df)),
            "average_order": float(df["revenue"].mean()),
            "median_order": float(df["revenue"].median()),
        },
        "charts": {
            "monthly": [
                {"label": str(label), "revenue": float(value)}
                for label, value in df.groupby("month")["revenue"].sum().sort_index().items()
            ],
            "product": [
                {"label": str(label), "revenue": float(value)}
                for label, value in df.groupby("product")["revenue"].sum().sort_values(ascending=False).items()
            ],
            "region": [
                {"label": str(label), "revenue": float(value)}
                for label, value in df.groupby("region")["revenue"].sum().sort_values(ascending=False).items()
            ],
            "age_group": [
                {"label": str(label), "revenue": float(value)}
                for label, value in df.groupby("age_group", observed=False)["revenue"].sum().items()
            ],
            "gender": [
                {"label": str(label), "revenue": float(value)}
                for label, value in df.groupby("gender")["revenue"].sum().sort_values(ascending=False).items()
            ],
        },
        "summary": summarize(df),
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/filters")
def filters() -> dict:
    df = get_sales()
    return {
        "start_date": df["order_date"].min().date().isoformat(),
        "end_date": df["order_date"].max().date().isoformat(),
        "regions": sorted(df["region"].unique().tolist()),
        "products": sorted(df["product"].unique().tolist()),
    }


@app.get("/dashboard")
def dashboard(
    start_date: date | None = None,
    end_date: date | None = None,
    regions: list[str] | None = Query(default=None),
    products: list[str] | None = Query(default=None),
) -> dict:
    return build_dashboard(filtered_sales(start_date, end_date, regions, products))


@app.post("/chat")
def chat(request: ChatRequest) -> dict[str, str]:
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(status_code=503, detail="AI chat is unavailable: configure OPENAI_API_KEY in the backend environment.")
    df = filtered_sales(request.start_date, request.end_date, request.regions, request.products)
    stats = summarize(df)
    context = SalesRetriever().retrieve(request.question, stats)
    history = [message.model_dump() for message in request.history]
    try:
        response = answer_question(request.question, context, history)
    except Exception:
        logger.exception("InsightForge model request failed")
        raise HTTPException(status_code=502, detail="The AI provider could not complete the request. Check the backend logs and model configuration.") from None
    return {"answer": response}

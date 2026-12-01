"""Shared data, retrieval, and answer-generation logic for InsightForge."""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).parent
DATA_PATH = PROJECT_DIR / "data" / "sales.csv"
load_dotenv(PROJECT_DIR / ".env")


def load_sales() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH, parse_dates=["order_date"])
    df["age_group"] = pd.cut(
        df["age"], bins=[0, 24, 34, 44, 54, 120],
        labels=["18–24", "25–34", "35–44", "45–54", "55+"],
    ).astype(str)
    df["month"] = df["order_date"].dt.to_period("M").astype(str)
    return df


def money(value: float) -> str:
    return f"${value:,.2f}"


def summarize(df: pd.DataFrame) -> dict[str, str]:
    if df.empty:
        return {"Overview": "No sales match the current filters."}

    monthly = df.groupby("month")["revenue"].sum().sort_index()
    trend = "There is not enough data to compare monthly sales."
    if len(monthly) > 1:
        change = (monthly.iloc[-1] / monthly.iloc[-2] - 1) * 100 if monthly.iloc[-2] else 0
        direction = "increased" if change >= 0 else "decreased"
        trend = (
            f"Revenue {direction} {abs(change):.1f}% from {monthly.index[-2]} "
            f"({money(monthly.iloc[-2])}) to {monthly.index[-1]} ({money(monthly.iloc[-1])})."
        )

    top_product = df.groupby("product")["revenue"].sum().sort_values(ascending=False)
    top_region = df.groupby("region")["revenue"].sum().sort_values(ascending=False)
    top_age = df.groupby("age_group")["revenue"].sum().sort_values(ascending=False)
    stats = {
        "Overview": (
            f"{len(df):,} orders generated {money(df['revenue'].sum())} revenue; "
            f"average order revenue was {money(df['revenue'].mean())}."
        ),
        "Sales performance over time": trend + " " + "; ".join(
            f"{month}: {money(value)}" for month, value in monthly.items()
        ),
        "Product analysis": (
            f"Top product by revenue: {top_product.index[0]} ({money(top_product.iloc[0])}). "
            + "; ".join(f"{k}: {money(v)}" for k, v in top_product.items())
        ),
        "Regional analysis": (
            f"Top region by revenue: {top_region.index[0]} ({money(top_region.iloc[0])}). "
            + "; ".join(f"{k}: {money(v)}" for k, v in top_region.items())
        ),
        "Customer demographics": (
            f"Top age group by revenue: {top_age.index[0]} ({money(top_age.iloc[0])}). "
            + "; ".join(f"Age {k}: {money(v)}" for k, v in top_age.items())
            + ". Revenue by gender: "
            + "; ".join(
                f"{k}: {money(v)}" for k, v in df.groupby("gender")["revenue"].sum().items()
            )
        ),
        "Statistical measures": (
            f"Order revenue median: {money(df['revenue'].median())}; standard deviation: "
            f"{money(df['revenue'].std(ddof=1) if len(df) > 1 else 0)}; "
            f"minimum: {money(df['revenue'].min())}; maximum: {money(df['revenue'].max())}."
        ),
    }
    return stats


class SalesRetriever:
    """Retrieve relevant precomputed pandas statistics for a natural-language question."""

    TOPIC_TERMS = {
        "Sales performance over time": ("time", "month", "trend", "growth", "change", "period", "when", "season"),
        "Product analysis": ("product", "item", "category", "best seller", "top seller"),
        "Regional analysis": ("region", "geograph", "location", "area", "territory"),
        "Customer demographics": ("customer", "demographic", "age", "gender", "segment"),
        "Statistical measures": ("median", "average", "mean", "standard deviation", "deviation", "spread", "minimum", "maximum", "distribution", "statistic"),
    }

    def retrieve(self, question: str, stats: dict[str, str]) -> list[str]:
        q = question.casefold()
        selected = [
            title for title, terms in self.TOPIC_TERMS.items()
            if any(term in q for term in terms)
        ]
        if not selected:
            selected = list(self.TOPIC_TERMS)
        return [f"{title}: {stats[title]}" for title in ["Overview", *selected] if title in stats]


def answer_question(question: str, context: list[str], history: list[dict[str, str]] | None = None) -> str:
    from langchain_core.messages import AIMessage, HumanMessage
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain_openai import ChatOpenAI

    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are InsightForge, a business intelligence assistant. Answer using only the retrieved sales statistics below. Give clear, concise insights and practical recommendations when supported by the data. State when the data does not support a conclusion. Do not invent figures or imply causation. Currency is USD.

Retrieved statistics:
{context}"""),
        MessagesPlaceholder("history"),
        ("human", "{question}"),
    ])
    messages = [
        HumanMessage(content=item["content"]) if item["role"] == "user"
        else AIMessage(content=item["content"])
        for item in (history or [])[-10:]
    ]
    chain = prompt | ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    result = chain.invoke({"context": "\n".join(context), "history": messages, "question": question})
    return str(result.content)

"""Run a reference-based QA evaluation of InsightForge through LangChain."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from insightforge import DATA_PATH, SalesRetriever, answer_question, load_sales, money, summarize

REPORT_PATH = Path(__file__).parent / "evaluation" / "results.json"


def make_examples() -> list[dict[str, str]]:
    """Build deterministic questions and reference answers from the bundled data."""
    df = load_sales()
    by_product = df.groupby("product")["revenue"].sum().sort_values(ascending=False)
    by_region = df.groupby("region")["revenue"].sum().sort_values(ascending=False)
    by_age = df.groupby("age_group")["revenue"].sum().sort_values(ascending=False)
    monthly = df.groupby("month")["revenue"].sum().sort_index()
    latest_change = (monthly.iloc[-1] / monthly.iloc[-2] - 1) * 100
    direction = "increased" if latest_change >= 0 else "decreased"
    stddev = df["revenue"].std(ddof=1)

    return [
        {"query": "What was total sales revenue?", "answer": f"Total revenue was {money(df['revenue'].sum())} across {len(df):,} orders."},
        {"query": "Which product generated the most revenue?", "answer": f"{by_product.index[0]} generated the most revenue: {money(by_product.iloc[0])}."},
        {"query": "Which region had the highest sales revenue?", "answer": f"{by_region.index[0]} was highest with {money(by_region.iloc[0])} in revenue."},
        {"query": "Which customer age group had the highest revenue?", "answer": f"Age group {by_age.index[0]} was highest with {money(by_age.iloc[0])} in revenue."},
        {
            "query": "What were the median and standard deviation of order revenue?",
            "answer": f"Median order revenue was {money(df['revenue'].median())}; standard deviation was {money(stddev)}.",
        },
        {
            "query": "How did sales change in the latest month compared with the previous month?",
            "answer": (
                f"Revenue {direction} {abs(latest_change):.1f}% from {monthly.index[-2]} "
                f"({money(monthly.iloc[-2])}) to {monthly.index[-1]} ({money(monthly.iloc[-1])})."
            ),
        },
    ]


def is_correct(result: dict) -> bool:
    text = " ".join(str(value) for value in result.values()).upper()
    if "INCORRECT" in text:
        return False
    return "CORRECT" in text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=REPORT_PATH, help="JSON report path")
    args = parser.parse_args()
    if not os.getenv("OPENAI_API_KEY"):
        parser.error("OPENAI_API_KEY is required; set it in .env or the environment before evaluation.")
    if not DATA_PATH.is_file():
        parser.error(f"Bundled dataset was not found at {DATA_PATH}.")

    from langchain_classic.evaluation.qa.eval_chain import QAEvalChain
    from langchain_openai import ChatOpenAI

    examples = make_examples()
    stats = summarize(load_sales())
    retriever = SalesRetriever()
    predictions = [
        {"result": answer_question(example["query"], retriever.retrieve(example["query"], stats))}
        for example in examples
    ]
    evaluator = QAEvalChain.from_llm(
        llm=ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    )
    grades = evaluator.evaluate(examples, predictions)

    cases = []
    for example, prediction, grade in zip(examples, predictions, grades, strict=True):
        verdict = is_correct(grade)
        cases.append({
            "question": example["query"], "reference": example["answer"],
            "prediction": prediction["result"], "grade": grade, "correct": verdict,
        })
    correct = sum(case["correct"] for case in cases)
    accuracy = correct / len(cases) if cases else 0.0
    report = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        "dataset": DATA_PATH.name,
        "cases": cases,
        "summary": {"correct": correct, "total": len(cases), "accuracy": accuracy},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for case in cases:
        print(f"{'PASS' if case['correct'] else 'FAIL'} | {case['question']}")
    print(f"Accuracy: {accuracy:.1%} ({correct}/{len(cases)})")
    print(f"Detailed report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

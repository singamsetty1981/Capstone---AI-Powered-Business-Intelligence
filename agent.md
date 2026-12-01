# Agent Guide

## Project overview

InsightForge is a local business-intelligence demo. FastAPI owns data access, dashboard aggregation, retrieval, and model requests. Streamlit is the UI and calls the backend over HTTP. `insightforge.py` contains shared pandas, retrieval, and LangChain logic.

## Important files

- `api.py`: FastAPI app and `/health`, `/filters`, `/dashboard`, and `/chat` endpoints.
- `app.py`: Streamlit UI; keep dashboard and chat requests routed through FastAPI.
- `insightforge.py`: shared data loading, summaries, retriever, and OpenAI answer chain.
- `evaluate.py`: reference-based `QAEvalChain` benchmark. Running it makes model API calls and may incur usage costs.
- `generate_data.py` and `data/sales.csv`: deterministic synthetic demo data.
- `security_report.md`: latest manual review and installed-dependency audit report.

## Development commands

Install dependencies into the project virtual environment with `python -m pip install -r requirements.txt`. Start the services from the project root in separate terminals:

```bash
.venv/bin/uvicorn api:app --reload
.venv/bin/streamlit run app.py
```

For containers, use `docker compose up --build` and `docker compose down`. The Compose setup builds one image and runs separate API and Streamlit services.

Use `http://127.0.0.1:8000/docs` to inspect the API schema. Keep the backend on loopback for local development; do not expose it publicly without authentication and rate limiting.

## Data and secrets

- Treat `data/sales.csv` as synthetic demonstration data. Do not add production or customer data without explicit direction.
- Never print, copy, or commit `.env` contents. Keep API credentials on the backend; do not include them in Streamlit requests or reports.
- `.env.example` may contain placeholder values only. Keep generated evaluation reports out of source control.

## Implementation guidance

- Preserve the API/UI boundary: new dashboard or chat behavior belongs in FastAPI and shared logic; Streamlit should present the returned data.
- Validate new request fields with Pydantic, bound user-controlled text and history, and return generic provider errors to clients while logging diagnostics server-side.
- Keep calculations in pandas and ensure LLM responses remain grounded in retrieved statistics.
- When changing the API, update its request/response behavior and the README together.
- Run targeted, non-costly checks for changed code. Do not run the live LLM evaluation unless the task explicitly requests it, since it sends paid model requests.
- Report clearly which checks ran and any environment limitations.

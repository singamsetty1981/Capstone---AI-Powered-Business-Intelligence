# InsightForge

InsightForge is a capstone demo for AI-powered business intelligence. It uses a FastAPI backend for sales metrics and RAG-backed chat, with a Streamlit dashboard as its user interface. The backend uses pandas, a custom statistics retriever, LangChain prompt chaining, and an OpenAI chat model. Its bundled synthetic dataset makes the project runnable without downloading business data.

## Features

- Filter dashboard metrics and charts by date, region, and product.
- View revenue trends by month and comparisons by product, region, customer age group, and gender.
- Analyze monthly sales, product and regional performance, customer age and gender, and revenue statistics (mean, median, standard deviation, minimum, and maximum).
- Ask questions in natural language. The custom retriever selects relevant pandas-calculated statistics and the LLM answers from that context.
- Keep short conversational context in the current Streamlit session. Chat history is not saved to disk.
- Evaluate answers against dataset-derived references with LangChain `QAEvalChain`.

## Run locally

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Set `OPENAI_API_KEY` in `.env` before launching. If you use a different model, set `OPENAI_MODEL` there as well. The dashboard works without a key, but AI chat requires one. Keep `INSIGHTFORGE_API_URL` set to the backend URL shown in `.env` unless you change the backend host or port.

Start the FastAPI backend and Streamlit UI in separate terminals from the project root:

```bash
# Terminal 1: backend API
.venv/bin/uvicorn api:app --reload

# Terminal 2: dashboard UI
.venv/bin/streamlit run app.py
```

The API docs are available at `http://127.0.0.1:8000/docs`. The Streamlit UI calls `/filters`, `/dashboard`, and `/chat` on the backend. The backend loads the API key from `.env`; do not expose it through frontend settings.

The `/dashboard` endpoint accepts optional `start_date`, `end_date`, repeated `regions`, and repeated `products` query parameters. The `/chat` endpoint accepts a JSON body with `question`, optional `history`, and the same filter fields. `/health` is a lightweight service check.

## Run with Docker

Copy `.env.example` to `.env` and set `OPENAI_API_KEY`, then build and start both containers:

```bash
docker compose up --build
```

Open the dashboard at `http://127.0.0.1:8502` and API docs at `http://127.0.0.1:8001/docs`. The API container receives `.env`; the Streamlit container only receives the internal API URL. Both ports are bound to loopback for local use. Stop the containers with `docker compose down`.

## Dataset

`data/sales.csv` contains 1,800 deterministic synthetic orders dated in 2025. It is generated with a fixed random seed and does not represent real business results. Recreate it with:

```bash
python generate_data.py
```

## How question answering works

Pandas calculates statistics from the currently filtered rows. `SalesRetriever` chooses relevant topic summaries based on question terms. A LangChain prompt passes those summaries and recent session messages to the OpenAI model, which is instructed to ground its response in the retrieved figures and identify unsupported questions. The current version uses calculated summaries rather than a vector database because the source is structured tabular data.

## Evaluate answer quality

Run the reference-based evaluation separately from the dashboard:

```bash
python evaluate.py
```

The command asks the configured OpenAI model to answer six benchmark questions, then uses LangChain `QAEvalChain` to grade the answers against references calculated from the bundled dataset. It prints individual grades and aggregate accuracy and writes details to `evaluation/results.json` (ignored by Git). Evaluation makes API calls and may incur provider usage costs. Choose another report path with `python evaluate.py --output path/to/report.json`.

# Sales Intelligence

A business analytics and sales prediction app. Upload a sales file, see how the business is doing,
forecast what comes next, and ask questions about your data in plain English.

![Dashboard](docs/screenshots/dashboard.png)

## What it does
- **Upload** CSV or Excel, choose which column is which, and get a report of every row removed in cleaning.
- **Dashboard** with revenue, orders, customers and charts by month, product, category and region.
- **Forecasting** that compares models on periods they have not seen, against a simple baseline.
- **Customer segments** from recency, order count and spend (k-means).
- **Churn risk**, learned at one date and tested at a later one.
- **Unusual sales**: days and single sales far from what is normal.
- **AI data analyst** that turns a question into a checked, read-only SQL query.
- **PDF and Excel reports** of the dashboard and every analysis you have run.

![Sales forecast](docs/screenshots/forecast.png)

## Architecture
```mermaid
flowchart LR
    UI[React + TypeScript] -->|/api| API[FastAPI]
    API --> S[Services]
    S --> A[analytics: cleaning, KPIs, charts, export]
    S --> M[ml: forecast, segments, churn, anomalies]
    S --> AI[ai: provider, query check, runner]
    S --> DB[(PostgreSQL)]
    AI --> LLM[Claude API]
    AI -->|read-only user| DB
```
Python 3.13, FastAPI, SQLAlchemy, Alembic, Pandas, Scikit-learn, statsmodels, Plotly, ReportLab and
openpyxl on the back; React, TypeScript, Vite and TanStack Query on the front.

## Run it with Docker
1. Copy `.env.example` to `.env`. Set `POSTGRES_PASSWORD`, a different password for the AI
   database user in the three `AI`/database URLs that need it, and a random `JWT_SECRET` of at
   least 32 characters.
2. `docker compose --profile app up -d --build`
3. Open http://localhost:8080.

## Run it for development
Needs Python 3.13, Node 24 or newer and Docker (for the database).

1. Set up `.env` as above, then `docker compose up -d --wait db`.
2. Backend, from `backend/`:
   ```
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   source .venv/bin/activate     # macOS and Linux
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --port 8010
   ```
3. Frontend, from `frontend/`: `npm install`, then `npm run dev`.

Open http://localhost:5180. API docs are at http://localhost:8010/docs.

## Try it
Register, upload `data/samples/sales_sample.csv` and import it with the suggested columns. The
sample is synthetic. It contains a few bad rows on purpose, so the cleaning report has something
to show, and two bulk orders for anomaly detection to find. `python data/samples/generate.py`
rebuilds it.

## Tests
- Backend, from `backend/` with the virtual environment active: `pytest` (uses the `sales_test`
  database, which it empties).
- Frontend, from `frontend/`: `npm test -- --run`.

## AI assistant
Set `ANTHROPIC_API_KEY` in `.env` to use it; without a key everything else still works. The model
(`claude-opus-5-5` by default, `LLM_MODEL` to change) writes one SQL query from your question. It
is given column names, the date range and the category and region names, never your rows, and it
never sees the result. The query is checked, then run by a separate read-only database user that
can only see the dataset in question, with limits on time, rows and columns. Each user can ask 10
questions a minute. Each question is a paid API call, so set a spending limit before putting the
app online.

## Decisions worth explaining
- **Forecasts** pick a model on one window and report its error on a later one. Partly covered
  months are left out, and if nothing beats "same as last value" the page says so.
- **Churn** never learns from the period it is tested on. A days-since-last-order rule competes
  with the models and is used when they do no better.
- **Cleaning refuses rather than guesses**: a column with decimal commas, or dates written in the
  other order, is rejected with an explanation.
- **The AI is not trusted**: query checks and database permissions each stop an unsafe query.

## Known limits
- Datasets cannot be deleted from the app yet, and there is no storage limit per user.
- Rate limits are kept in memory, so they assume a single API process.
- The PDF's built-in font has no Indian-language characters; use the Excel report for those names.
- Reports group thousands as 1,000,000, while the screens use the Indian 10,00,000.
- Not hardened for public hosting: it needs HTTPS in front of it first.

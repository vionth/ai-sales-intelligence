# Sales Intelligence

AI-powered business intelligence and sales prediction: upload sales data, explore it, forecast
sales and ask an AI analyst. Built in phases; accounts, upload, column mapping, data cleaning, the dashboard and sales forecasting, the AI assistant, customer segments, churn risk and anomaly
detection, and PDF and Excel reports are done.

## Requirements
Python 3.13, Node 24 or newer, Docker.

## Setup
1. Copy `.env.example` to `.env`. Set the same database password in all three places and a
   random `JWT_SECRET` of at least 32 characters.
2. Start the database: `docker compose up -d --wait db`
3. Backend, from `backend/`. Create and activate a virtual environment:
   ```
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   source .venv/bin/activate     # macOS and Linux
   ```
   Then install and run:
   ```
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --port 8010
   ```
4. Frontend, from `frontend/`: `npm install`, then `npm run dev`

Open http://localhost:5180. API docs are at http://localhost:8010/docs.

## AI assistant
Set `ANTHROPIC_API_KEY` in `.env` to use it; without a key everything else still works. The model
(`claude-opus-5-5` by default, `LLM_MODEL` to change) writes one SQL query from your question and
never sees your rows. The query is checked, then run by a separate read-only database user that can
only see the dataset in question, with limits on time, rows and columns. Each user can ask 10
questions a minute. Each question
is a paid API call, so add a spending limit before putting the app online.

## Reports
From an imported dataset, download a PDF or Excel report with the dashboard and every analysis you
have run. The PDF's built-in font has no Indian-language characters, so names written in those
scripts need the Excel report.

## Try it
Register, upload `data/samples/sales_sample.csv` and import it with the suggested columns. The
sample is synthetic. It contains a few bad rows on purpose, so the cleaning report has
something to show, and two bulk orders for anomaly detection to find. `python data/samples/generate.py` rebuilds it.

## Tests
- Backend, from `backend/`: `pytest` with the virtual environment active (uses the `sales_test` database, which it empties)
- Frontend, from `frontend/`: `npm test -- --run`

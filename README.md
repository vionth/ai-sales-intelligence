# Sales Intelligence

AI-powered business intelligence and sales prediction: upload sales data, explore it, forecast
sales and ask an AI analyst. Built in phases; accounts, upload, column mapping, data cleaning, the dashboard and sales forecasting are done.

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

## Try it
Register, upload `data/samples/sales_sample.csv` and import it with the suggested columns. The
sample is synthetic and contains a few bad rows on purpose, so the cleaning report has
something to show. `python data/samples/generate.py` rebuilds it.

## Tests
- Backend, from `backend/`: `pytest` with the virtual environment active (uses the `sales_test` database, which it empties)
- Frontend, from `frontend/`: `npm test -- --run`

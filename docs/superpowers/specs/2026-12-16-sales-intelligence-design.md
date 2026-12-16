# AI-Powered Business Intelligence & Sales Prediction System: design

Approved 2026-12-16.

## Intent
A portfolio project that must be easy to open, try and explain. Balanced across full-stack and ML.

## Goals
Upload CSV/Excel sales data, clean and validate it, show a dashboard and charts, forecast sales,
segment customers, predict churn, detect anomalies, answer questions through an AI analyst,
and export PDF and Excel reports. A fully working system, not a mockup or notebooks.

## Non-goals
Microservices. Live deployment without separate approval.

## Approaches
| Approach | Trade-off |
|---|---|
| React + FastAPI (chosen) | More code, but a real product with login and custom design |
| Streamlit | Fast and all Python, but limited design control |
| Dash | All Python with strong Plotly dashboards, but callbacks get complex |

## Rules
- Clean, modular code with error handling and logging.
- Validate uploads before processing.
- No hardcoded metrics or predictions; every chart uses actual dataset values.
- Train and test ML models properly and report metrics.
- API keys only in environment variables.
- AI SQL is read-only and validated before execution; queries are parameterized.
- Unit and integration tests, sample datasets, clear README.
- One phase at a time: run tests, then explain what changed and how to test it.
- No commit, push or deploy without permission.

## Architecture
React app -> FastAPI -> services -> analytics / ML -> PostgreSQL.
The AI module calls the LLM provider (Claude by default) through a provider interface.
Only the backend talks to the database and the LLM.

## Stack
- Frontend: React, TypeScript, Vite, React Router, TanStack Query, react-plotly.js, Vitest
- Backend: Python, FastAPI, Uvicorn, SQLAlchemy, Alembic, psycopg, Pydantic, PyJWT, pytest
- Data/ML: Pandas, NumPy, Plotly, Scikit-learn, statsmodels, openpyxl, ReportLab
- AI: Anthropic SDK, sqlglot
- Database: PostgreSQL in Docker

## Folder structure
```
sales-intelligence/
  frontend/src/     pages, components, api
  backend/app/
    api/ services/ analytics/ ml/ ai/ db/ core/
  backend/tests/    unit, integration
  data/samples/
  docker-compose.yml
  README.md
```

## Database
| Table | Holds |
|---|---|
| users | login details |
| datasets | owner, file name, column mapping, status, cleaning summary |
| sales_records | dataset, order ID, date, customer, product, category, region, quantity, price, amount |
| analysis_runs | dataset, type, settings, results, accuracy scores |
| chat_messages | dataset, question, SQL used, answer |

Every user sees only their own datasets.

## API
- POST /auth/register, /auth/login
- POST /datasets
- POST /datasets/{id}/mapping
- GET /datasets, /datasets/{id}
- GET /datasets/{id}/dashboard, /datasets/{id}/charts
- POST /datasets/{id}/analyses/{type}   (forecast, segments, churn, anomalies)
- GET /analyses/{id}
- POST /datasets/{id}/chat
- GET /datasets/{id}/report?format=pdf|xlsx

## Module decisions
- Upload: the user maps columns. Modules that need a missing column (for example customer ID)
  are switched off with a reason.
- Churn: no purchase within a set window (default 90 days); features come only from data before it.
- Forecasting: split by time, compare against a naive baseline.
- AI assistant: read-only database user, only the user's own dataset visible, single SELECT only,
  query time limit and row limit. The LLM gets column names and summaries, not raw customer records.

## Phases
1. Setup, database, login
2. Upload, column mapping, cleaning
3. Dashboard and charts
4. Forecasting
5. AI assistant
6. Segmentation, churn, anomalies
7. Reports
8. README and Docker

## Left to the builder
Screen layout and visual design, internal function boundaries, sample data source.

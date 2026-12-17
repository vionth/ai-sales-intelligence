# Phase 2: Upload, Column Mapping, Cleaning

**Goal:** A logged-in user uploads a CSV or Excel file, maps its columns, and gets cleaned rows in PostgreSQL with a report of what was removed.

**Spec:** `docs/superpowers/specs/2026-12-16-sales-intelligence-design.md`. Executed in-session, test first.

## Decisions
- Tables `datasets` (owner, filename, status `uploaded`/`ready`, columns, mapping, cleaning summary, raw file) and `sales_records` (cascade on dataset). The raw file is stored so columns can be re-mapped.
- Limits: `.csv` or `.xlsx`, 20 MB, 200,000 rows, 200 columns, 200 MB unpacked.
- Fields: `order_date` (required); `amount`, or both `quantity` and `unit_price` (required); optional `order_id`, `customer_id`, `product`, `category`, `region`.
- Dates: ISO dates and Excel date cells are read as they are. For `05/01/2026` the user picks day-first (default) or month-first.
- Numbers: currency symbols and thousands commas are accepted. A column that looks like it uses a decimal comma (`12,50`, `1.234,56`) is refused as a whole, never guessed. So is the wrong day/month order.
- Cleaning: drop empty rows and rows with a bad date or amount. Exact duplicate rows are removed only when an order ID is mapped; otherwise they are kept and counted, because they can be real sales. Negative amounts are returns: kept and counted.
- If no row survives, respond 422 and change nothing.
- Missing `customer_id` switches off segmentation and churn, with a reason.
- Another user's dataset is 404.

## API
| Endpoint | Result |
|---|---|
| `POST /api/datasets` (multipart `file`) | 201 dataset with `columns`, `preview` (5 rows), `suggested_mapping` |
| `GET /api/datasets` | the user's datasets, newest first |
| `GET /api/datasets/{id}` | the same detail as upload |
| `POST /api/datasets/{id}/mapping` `{mapping, date_order}` | dataset, status `ready`, with `summary` and `unavailable` |

## Tasks
1. `analytics/files.py` (`read_table(filename, data) -> DataFrame`) and `analytics/cleaning.py` (`suggest_mapping(columns)`, `clean(frame, mapping, date_order) -> (DataFrame, summary)`), unit tested.
2. Models, migration `0002`, `services/datasets.py`, `api/datasets.py`, integration tested.
3. Frontend: dataset list with upload, mapping page, cleaning report; shared `Layout`.
4. `data/samples/` generator and sample file, README, browser check, review.

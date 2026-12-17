import re
from datetime import date, datetime

import pandas as pd

TEXT_FIELDS = ("order_id", "customer_id", "product", "category", "region")
NUMBER_FIELDS = ("quantity", "unit_price", "amount")
FIELDS = ("order_date", *TEXT_FIELDS, *NUMBER_FIELDS)
MAX_TEXT = 255
# numeric(14, 2) in the database
MAX_NUMBER = 10**12

_ALIASES = {
    "order_id": ("orderid", "orderno", "ordernumber", "invoice", "invoiceno", "invoiceid", "billno"),
    "order_date": ("orderdate", "date", "invoicedate", "saledate", "transactiondate", "billdate"),
    "customer_id": ("customerid", "customer", "customername", "clientid", "client"),
    "product": ("product", "productname", "item", "itemname", "description", "sku"),
    "category": ("category", "productcategory"),
    "region": ("region", "state", "city", "country", "zone", "area"),
    "quantity": ("quantity", "qty", "units", "unitssold"),
    "unit_price": ("unitprice", "price", "rate"),
    "amount": ("amount", "sales", "total", "revenue", "totalamount", "netamount", "salesamount"),
}
# Western (1,234,567) or Indian (12,34,567) grouping, never a two-digit last group.
_NUMBER = re.compile(r"-?(\d{1,3}(,\d{3})+|\d{1,2}(,\d{2})*,\d{3}|\d+)(\.\d+)?")
_DECIMAL_COMMA = re.compile(r",\d{1,2}$|\.\d{3},|\.\d{3}\.")
_DOTTED_THOUSANDS = re.compile(r"-?\d{1,3}\.\d{3}")
_PLAIN_DECIMALS = re.compile(r"\.\d{1,2}$")
_TOTAL_WORD = re.compile(r"\s*(grand[ -]?|sub[ -]?)?totals?\s*:?\s*", re.IGNORECASE)
# Excel's subtotal rows are labelled "<group> Total".
_GROUP_TOTAL = re.compile(r".*\stotal\s*:?\s*", re.IGNORECASE)
_IDENTITY_FIELDS = ("order_id", "customer_id", "product")
_EARLIEST_YEAR = 1990
_ISO_DATE = re.compile(r"\d{4}-\d{1,2}-\d{1,2}([ T]\d{1,2}:\d{2}.*)?")
_LOCAL_DATE = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2}|\d{4})( \d{1,2}:\d{2}.*)?")
_NAMED_DATE_FORMATS = ("%d %b %Y", "%d-%b-%Y", "%d-%b-%y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y")


class CleaningError(ValueError):
    pass


def suggest_mapping(columns: list[str]) -> dict[str, str]:
    by_key = {re.sub(r"[^a-z0-9]", "", name.lower()): name for name in columns}
    suggested = {}
    for field, aliases in _ALIASES.items():
        match = next((by_key[alias] for alias in aliases if alias in by_key), None)
        if match:
            suggested[field] = match
    return suggested


def _to_date(value: object, date_order: str) -> date | None:
    parsed = _read_date(value, date_order)
    # A mistyped year would stretch every chart across centuries.
    if parsed is None or not _EARLIEST_YEAR <= parsed.year <= date.today().year + 1:
        return None
    return parsed


def _read_date(value: object, date_order: str) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    try:
        if _ISO_DATE.fullmatch(text):
            return datetime.strptime(re.split("[ T]", text)[0], "%Y-%m-%d").date()
        match = _LOCAL_DATE.fullmatch(text)
        if match:
            first, second, year = (int(part) for part in match.groups()[:3])
            day, month = (first, second) if date_order == "dmy" else (second, first)
            return date(year + 2000 if year < 100 else year, month, day)
    except ValueError:
        return None
    for pattern in _NAMED_DATE_FORMATS:
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


def _number_text(value: object) -> str:
    text = re.sub(r"(?i)rs\.?|inr|[₹$€£\s]", "", str(value))
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    return text


def _to_number(value: object) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
    else:
        text = _number_text(value)
        if not _NUMBER.fullmatch(text):
            return None
        number = float(text.replace(",", ""))
    # Compare after rounding: that is what the database stores.
    return number if abs(round(number, 2)) < MAX_NUMBER else None


def _check_number_format(source: pd.DataFrame, mapping: dict[str, str]) -> None:
    """Refuse a column that may use a decimal comma, rather than read it 100 or 1000 times off."""
    for field in NUMBER_FIELDS:
        if field not in mapping:
            continue
        texts = [_number_text(v) for v in source[mapping[field]] if isinstance(v, str)]
        comma = any(_DECIMAL_COMMA.search(text) for text in texts)
        dotted = (
            field != "quantity"
            and any(_DOTTED_THOUSANDS.fullmatch(text) for text in texts)
            and not any(_PLAIN_DECIMALS.search(text) for text in texts)
        )
        if comma or dotted:
            raise CleaningError(
                f"The {mapping[field]} column looks like it uses a comma for decimals or a dot for "
                "thousands. Save it with a dot for decimals, such as 1234.50, and upload again"
            )


def _check_date_order(values: pd.Series, date_order: str) -> None:
    """Refuse the chosen order when more dates can only be read the other way round."""
    day_first = month_first = 0
    for value in values:
        match = _LOCAL_DATE.fullmatch(value.strip()) if isinstance(value, str) else None
        if match:
            first, second = int(match[1]), int(match[2])
            day_first += first > 12 >= second
            month_first += second > 12 >= first
    against, for_chosen = (month_first, day_first) if date_order == "dmy" else (day_first, month_first)
    if against > for_chosen:
        other = "month first" if date_order == "dmy" else "day first"
        raise CleaningError(f"These dates look like they are written {other}. Change the date setting")


def _to_text(value: object) -> str | None:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()[:MAX_TEXT] or None


def _total_rows(source: pd.DataFrame, mapping: dict[str, str]) -> pd.Series:
    """Footer and subtotal rows, which would count the sales above them a second time."""
    fields = [f for f in ("order_date", *TEXT_FIELDS) if f in mapping]
    found = []
    for values in source[[mapping[f] for f in fields]].itertuples(index=False, name=None):
        cells = {f: v.strip() if isinstance(v, str) else v for f, v in zip(fields, values)}
        # A real sale has a plain date, so a name such as "Colgate Total" stays.
        dated = _to_date(cells["order_date"], "dmy") or _to_date(cells["order_date"], "mdy")
        labels = [
            f for f, v in cells.items()
            if isinstance(v, str) and (_TOTAL_WORD.fullmatch(v) or (not dated and _GROUP_TOTAL.fullmatch(v)))
        ]
        found.append(bool(labels) and not any(cells.get(f) for f in _IDENTITY_FIELDS if f not in labels))
    return pd.Series(found, index=source.index, dtype=bool)


def _check_mapping(columns: list[str], mapping: dict[str, str]) -> None:
    unknown_fields = sorted(set(mapping) - set(FIELDS))
    if unknown_fields:
        raise CleaningError(f"Unknown field: {', '.join(unknown_fields)}")
    missing = sorted(set(mapping.values()) - set(columns))
    if missing:
        raise CleaningError(f"Column not in the file: {', '.join(missing)}")
    if "order_date" not in mapping:
        raise CleaningError("Choose the order date column")
    if "amount" not in mapping and not {"quantity", "unit_price"} <= set(mapping):
        raise CleaningError("Choose the amount column, or both quantity and unit price")


def clean(
    frame: pd.DataFrame, mapping: dict[str, str], date_order: str = "dmy"
) -> tuple[pd.DataFrame, dict]:
    """Return rows ready to store, one column per field, and a report of what was removed."""
    _check_mapping(list(frame.columns), mapping)
    empty = frame.apply(lambda column: column.astype(str).str.strip().eq("")).all(axis=1)
    source = frame[~empty]
    total_row = _total_rows(source, mapping)
    source = source[~total_row]

    duplicated = source.astype(str).duplicated()
    remove_duplicates = "order_id" in mapping
    if remove_duplicates:
        source = source[~duplicated]

    _check_number_format(source, mapping)
    _check_date_order(source[mapping["order_date"]], date_order)

    def parse(field: str, convert) -> pd.Series:
        if field not in mapping:
            return pd.Series([None] * len(source), index=source.index, dtype=object)
        # object dtype keeps None instead of turning it into NaN
        return pd.Series([convert(v) for v in source[mapping[field]]], index=source.index, dtype=object)

    rows = pd.DataFrame(index=source.index)
    rows["order_date"] = parse("order_date", lambda v: _to_date(v, date_order))
    for field in TEXT_FIELDS:
        rows[field] = parse(field, _to_text)
    for field in NUMBER_FIELDS:
        rows[field] = parse(field, _to_number)
    if "amount" not in mapping:
        rows["amount"] = pd.Series(
            [
                None if q is None or p is None or abs(round(q * p, 2)) >= MAX_NUMBER else round(q * p, 2)
                for q, p in zip(rows["quantity"], rows["unit_price"])
            ],
            index=rows.index,
            dtype=object,
        )

    bad_date = rows["order_date"].isna()
    bad_amount = rows["amount"].isna() & ~bad_date
    rows = rows[~bad_date & ~bad_amount]
    if rows.empty:
        raise CleaningError("No row has both a valid date and a valid amount. Check the column choices")

    summary = {
        "rows_read": len(frame),
        "rows_imported": len(rows),
        "removed": {
            "empty": int(empty.sum()),
            "total_row": int(total_row.sum()),
            "duplicate": int(duplicated.sum()) if remove_duplicates else 0,
            "bad_date": int(bad_date.sum()),
            "bad_amount": int(bad_amount.sum()),
        },
        "duplicates_kept": 0 if remove_duplicates else int(duplicated.sum()),
        "negative_amounts": int((rows["amount"].astype(float) < 0).sum()),
    }
    return rows.reset_index(drop=True), summary

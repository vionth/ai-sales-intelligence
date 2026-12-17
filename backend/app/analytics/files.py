import csv
import io
import zipfile
from collections.abc import Iterable, Iterator

import pandas as pd
from openpyxl import load_workbook

MAX_BYTES = 20 * 1024 * 1024
MAX_UNPACKED_BYTES = 200 * 1024 * 1024
MAX_ROWS = 200_000
MAX_COLUMNS = 200


class FileError(ValueError):
    pass


def _decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def _csv_rows(data: bytes) -> Iterator[list]:
    text = _decode(data)
    if "\x00" in text:
        raise FileError("The file is not a text CSV file")
    header = next(iter(text.splitlines()), "")
    separator = max(",;\t|", key=header.count)
    # Blank lines come through as [] and are not rows.
    return (row for row in csv.reader(io.StringIO(text, newline=""), delimiter=separator) if row)


def _excel_rows(data: bytes) -> Iterator[list]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > MAX_UNPACKED_BYTES:
            raise FileError("The workbook is too large when unpacked")
    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    for row in book.active.iter_rows(values_only=True):
        yield ["" if value is None else value for value in row]


def _to_frame(rows: Iterable[list]) -> pd.DataFrame:
    """Build a table from a header row and data rows, refusing to drop any value."""
    header: list[str] | None = None
    body: list[list] = []
    for number, row in enumerate(rows, start=1):
        while row and str(row[-1]).strip() == "":
            row = row[:-1]
        if len(row) > MAX_COLUMNS:
            raise FileError(f"The file has more than {MAX_COLUMNS} columns")
        if header is None:
            header = [str(value).strip() for value in row]
            if len(set(header)) != len(header):
                raise FileError("Two columns have the same name. Rename one and upload again")
            continue
        if len(row) > len(header):
            raise FileError(f"Row {number} has more values than there are column names")
        body.append(list(row) + [""] * (len(header) - len(row)))
        if len(body) > MAX_ROWS:
            raise FileError(f"The file has more than {MAX_ROWS:,} rows")
    if not header or not body:
        raise FileError("The file has no data rows")
    return pd.DataFrame(body, columns=header, dtype=object)


def read_table(filename: str, data: bytes) -> pd.DataFrame:
    """Parse an uploaded file, keeping cell values as written."""
    readers = {".csv": _csv_rows, ".xlsx": _excel_rows}
    reader = readers.get(filename[filename.rfind(".") :].lower())
    if reader is None:
        raise FileError("Upload a .csv or .xlsx file")
    if len(data) > MAX_BYTES:
        raise FileError("The file is larger than 20 MB")
    try:
        return _to_frame(reader(data))
    except FileError:
        raise
    except Exception as exc:
        raise FileError("The file could not be read. Check that it is a valid CSV or Excel file") from exc

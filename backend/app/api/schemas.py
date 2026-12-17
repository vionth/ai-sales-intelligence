from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field

MIN_PASSWORD = 8
MAX_PASSWORD = 128

Email = Annotated[EmailStr, BeforeValidator(lambda v: v.strip().lower() if isinstance(v, str) else v)]


class RegisterRequest(BaseModel):
    email: Email
    password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(max_length=MAX_PASSWORD)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MappingRequest(BaseModel):
    mapping: dict[str, str]
    date_order: Literal["dmy", "mdy"] = "dmy"


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    status: str
    row_count: int
    created_at: datetime


class DatasetDetail(DatasetOut):
    columns: list[str]
    preview: list[dict[str, str]]
    suggested_mapping: dict[str, str]
    mapping: dict[str, str] | None
    date_order: str
    summary: dict | None
    unavailable: dict[str, str]


class Kpis(BaseModel):
    revenue: float
    returns: float
    rows: int
    orders: int | None
    average_order_value: float | None
    customers: int | None
    date_from: date
    date_to: date


class ChartRow(BaseModel):
    label: str
    value: float


class Chart(BaseModel):
    id: str
    title: str
    note: str | None
    figure: dict
    table: list[ChartRow]


class ReportTable(BaseModel):
    title: str
    columns: list[str]
    rows: list[list[str]]


class Report(BaseModel):
    summary: list[str]
    charts: list[Chart]
    tables: list[ReportTable]


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    created_at: datetime
    report: Report


class ChatRequest(BaseModel):
    question: Annotated[str, BeforeValidator(lambda v: v.strip() if isinstance(v, str) else v)] = Field(
        min_length=1, max_length=500
    )


class ChatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question: str
    sql: str | None
    explanation: str
    columns: list[str]
    rows: list[list[str]]
    truncated: bool

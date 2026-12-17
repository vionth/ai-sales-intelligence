"""chat messages, and a read-only database user for the AI assistant"""
import sqlalchemy as sa
from alembic import op
from psycopg import sql
from sqlalchemy.engine import make_url

from app.core.config import get_settings

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _run(statement: sql.Composable) -> None:
    connection = op.get_bind().connection.driver_connection
    connection.execute(statement)


def upgrade() -> None:
    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dataset_id", sa.Integer(), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("question", sa.String(500), nullable=False),
        sa.Column("sql", sa.Text()),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("columns", sa.JSON(), nullable=False),
        sa.Column("rows", sa.JSON(), nullable=False),
        sa.Column("truncated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    login = make_url(get_settings().ai_database_url)
    # This migration makes the user read-only, which would break the app's own user.
    if login.username == make_url(get_settings().database_url).username:
        raise RuntimeError("AI_DATABASE_URL must use a different database user from DATABASE_URL")
    user = sql.Identifier(login.username)
    # Database users are shared by every database on the server, so it may exist already.
    if not op.get_bind().scalar(sa.text("SELECT 1 FROM pg_roles WHERE rolname = :name"), {"name": login.username}):
        _run(sql.SQL("CREATE ROLE {} LOGIN").format(user))
    _run(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(user, sql.Literal(login.password)))
    for setting, value in (
        ("statement_timeout", "5s"),
        ("default_transaction_read_only", "on"),
        ("search_path", "ai"),
        ("temp_file_limit", "100MB"),
    ):
        _run(sql.SQL("ALTER ROLE {} SET {} = {}").format(user, sql.Identifier(setting), sql.Literal(value)))

    op.execute("CREATE SCHEMA ai")
    # The view runs with its owner's rights, so the AI user needs no access to the tables.
    op.execute(
        "CREATE VIEW ai.sales WITH (security_barrier) AS "
        "SELECT order_id, order_date, customer_id, product, category, region, quantity, unit_price, amount "
        "FROM public.sales_records "
        "WHERE dataset_id = NULLIF(current_setting('app.dataset_id', true), '')::int"
    )
    _run(sql.SQL("GRANT USAGE ON SCHEMA ai TO {}").format(user))
    _run(sql.SQL("GRANT SELECT ON ai.sales TO {}").format(user))
    # Without this a query could point the view at another dataset.
    op.execute("REVOKE EXECUTE ON FUNCTION pg_catalog.set_config(text, text, boolean) FROM PUBLIC")


def downgrade() -> None:
    op.execute("GRANT EXECUTE ON FUNCTION pg_catalog.set_config(text, text, boolean) TO PUBLIC")
    op.execute("DROP SCHEMA ai CASCADE")
    op.drop_table("chat_messages")
    _run(sql.SQL("ALTER ROLE {} NOLOGIN").format(sql.Identifier(make_url(get_settings().ai_database_url).username)))

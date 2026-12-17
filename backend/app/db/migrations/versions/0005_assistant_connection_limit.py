"""limit the AI assistant's database connections, so it cannot use up the app's"""
from alembic import op
from psycopg import sql
from sqlalchemy.engine import make_url

from app.core.config import get_settings

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def _set_limit(limit: int) -> None:
    user = sql.Identifier(make_url(get_settings().ai_database_url).username)
    statement = sql.SQL("ALTER ROLE {} CONNECTION LIMIT {}").format(user, sql.Literal(limit))
    op.get_bind().connection.driver_connection.execute(statement)


def upgrade() -> None:
    _set_limit(10)


def downgrade() -> None:
    _set_limit(-1)

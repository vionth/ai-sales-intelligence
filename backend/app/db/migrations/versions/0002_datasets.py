"""create datasets and sales records"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "datasets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("columns", sa.JSON(), nullable=False),
        sa.Column("preview", sa.JSON(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("mapping", sa.JSON()),
        sa.Column("date_order", sa.String(3), nullable=False),
        sa.Column("summary", sa.JSON()),
        sa.Column("raw_file", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "sales_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dataset_id", sa.Integer(), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("order_id", sa.String(255)),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("customer_id", sa.String(255)),
        sa.Column("product", sa.String(255)),
        sa.Column("category", sa.String(255)),
        sa.Column("region", sa.String(255)),
        sa.Column("quantity", sa.Numeric(16, 3)),
        sa.Column("unit_price", sa.Numeric(14, 2)),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("sales_records")
    op.drop_table("datasets")

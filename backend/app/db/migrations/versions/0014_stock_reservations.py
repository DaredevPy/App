import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column(
            "payment_method",
            sa.String(length=20),
            nullable=False,
            server_default="pix",
        ),
    )
    op.create_check_constraint(
        "ck_orders_payment_method_valid",
        "orders",
        "payment_method in ('pix','cartao','boleto')",
    )
    op.create_check_constraint(
        "ck_inventory_quantity_non_negative",
        "inventory",
        "quantity >= 0",
    )
    op.create_table(
        "stock_reservations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("order_item_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="ativa",
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("extended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payment_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("quantity > 0", name="ck_stock_reservations_quantity_positive"),
        sa.CheckConstraint(
            "status in ('ativa','convertida','liberada','expirada')",
            name="ck_stock_reservations_status_valid",
        ),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_item_id"], ["order_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["variant_id"], ["product_variants.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_stock_reservations_order_id", "stock_reservations", ["order_id"], unique=False
    )
    op.create_index(
        "ix_stock_reservations_variant_status",
        "stock_reservations",
        ["variant_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_stock_reservations_expires_at",
        "stock_reservations",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_stock_reservations_order_item_id",
        "stock_reservations",
        ["order_item_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_stock_reservations_order_item_id", table_name="stock_reservations")
    op.drop_index("ix_stock_reservations_expires_at", table_name="stock_reservations")
    op.drop_index("ix_stock_reservations_variant_status", table_name="stock_reservations")
    op.drop_index("ix_stock_reservations_order_id", table_name="stock_reservations")
    op.drop_table("stock_reservations")
    op.drop_constraint("ck_inventory_quantity_non_negative", "inventory", type_="check")
    op.drop_constraint("ck_orders_payment_method_valid", "orders", type_="check")
    op.drop_column("orders", "payment_method")

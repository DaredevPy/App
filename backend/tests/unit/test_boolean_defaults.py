import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.models.category import Category
from app.models.product_variant import ProductVariant
from app.models.user import User


@pytest.mark.parametrize(
    "table",
    [Category.__table__, ProductVariant.__table__, User.__table__],
    ids=["categories", "product_variants", "users"],
)
def test_is_active_default_compiles_for_postgresql(table) -> None:
    ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))

    assert "is_active BOOLEAN DEFAULT true NOT NULL" in ddl
    assert "true()" not in ddl

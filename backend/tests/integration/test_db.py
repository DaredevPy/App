import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models import Store


def test_connection(db_session) -> None:
    assert db_session.execute(text("SELECT 1")).scalar_one() == 1


def test_store_persistence(db_session) -> None:
    store = Store(id=uuid.uuid4(), name="Loja Teste", subdomain="loja-teste")
    db_session.add(store)
    db_session.commit()

    found = db_session.query(Store).filter_by(subdomain="loja-teste").one()
    assert isinstance(found.id, uuid.UUID)
    assert found.name == "Loja Teste"
    assert found.created_at is not None


def test_subdomain_is_unique(db_session) -> None:
    db_session.add(Store(id=uuid.uuid4(), name="Loja A", subdomain="unica"))
    db_session.commit()
    db_session.add(Store(id=uuid.uuid4(), name="Loja B", subdomain="unica"))

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

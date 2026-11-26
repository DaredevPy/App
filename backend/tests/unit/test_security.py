from app.core.security import (
    PRODUCTION_ARGON2_PARAMETERS,
    argon2_parameters,
    hash_password,
    hash_token,
    verify_password,
)


def test_password_hash_and_verification() -> None:
    password_hash = hash_password("Senha@123")
    assert password_hash != "Senha@123"
    assert verify_password("Senha@123", password_hash) is True
    assert verify_password("senha-errada", password_hash) is False


def test_session_token_hash_is_stable_and_not_the_token() -> None:
    token = "abc.def.ghi"
    digest = hash_token(token)
    assert len(digest) == 64
    assert digest == hash_token(token)
    assert token not in digest


def test_default_argon2_parameters_are_strong(monkeypatch) -> None:
    monkeypatch.delenv("TEST_ARGON2_FAST", raising=False)
    params = argon2_parameters()
    assert params == PRODUCTION_ARGON2_PARAMETERS
    assert params["time_cost"] >= 3
    assert params["memory_cost"] >= 65536
    assert params["parallelism"] >= 4

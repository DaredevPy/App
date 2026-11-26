import hashlib
import os
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

PRODUCTION_ARGON2_PARAMETERS = {
    "time_cost": 3,
    "memory_cost": 65536,
    "parallelism": 4,
    "hash_len": 32,
    "salt_len": 16,
}

TEST_ARGON2_PARAMETERS = {
    "time_cost": 1,
    "memory_cost": 8192,
    "parallelism": 1,
    "hash_len": 32,
    "salt_len": 16,
}


def argon2_parameters() -> dict[str, int]:
    if os.getenv("TEST_ARGON2_FAST") == "1":
        return dict(TEST_ARGON2_PARAMETERS)
    return dict(PRODUCTION_ARGON2_PARAMETERS)


_password_hasher = PasswordHasher(**argon2_parameters())


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

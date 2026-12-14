"""Password hashing and safe legacy-file storage utilities."""

import hashlib
import hmac
import os
import secrets
import threading
from pathlib import Path

_PASSWORD_LOCK = threading.Lock()
_DEFAULT_ITERATIONS = 600_000


def hash_password(
    password: str,
    *,
    salt: bytes | None = None,
    iterations: int = _DEFAULT_ITERATIONS,
) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 and a random salt."""
    if not isinstance(password, str) or not password:
        raise ValueError("password must be a non-empty string")
    if iterations < 1:
        raise ValueError("iterations must be positive")
    salt = secrets.token_bytes(16) if salt is None else salt
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    """Verify a password without revealing why malformed input failed."""
    try:
        algorithm, iterations_text, salt_hex, expected_hex = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        candidate = hash_password(
            password,
            salt=bytes.fromhex(salt_hex),
            iterations=int(iterations_text),
        )
    except (AttributeError, TypeError, ValueError):
        return False
    return hmac.compare_digest(candidate, encoded)


def store_password(user_id: int, password: str, path: str | os.PathLike) -> None:
    """Store only a salted hash; the file is closed even after an error."""
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id < 1:
        raise ValueError("user_id must be a positive integer")
    encoded = hash_password(password)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with _PASSWORD_LOCK, destination.open("a", encoding="utf-8") as file:
        file.write(f"{user_id}:{encoded}\n")

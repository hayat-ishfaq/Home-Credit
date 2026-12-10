"""API key generation and one-way hashing."""

import hashlib
import secrets
from typing import Literal

ApiKeyScope = Literal["score", "batch"]
VALID_API_KEY_SCOPES = frozenset({"score", "batch"})


def generate_api_key() -> str:
    """Generate an API key containing at least 32 bytes of entropy."""
    return f"cl_{secrets.token_urlsafe(32)}"


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()

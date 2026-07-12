"""Password hashing helpers backed by Django's password hashers."""

from __future__ import annotations

from django.contrib.auth.hashers import check_password, identify_hasher, make_password


def hash_password(plain: str) -> str:
    """Return a Django password hash for *plain*, or *plain* if already hashed."""
    try:
        identify_hasher(plain)
    except ValueError:
        return make_password(plain)
    return plain


def verify_password(plain: str, stored: str) -> bool:
    """Check *plain* against *stored*, supporting legacy plain-text values."""
    try:
        identify_hasher(stored)
    except ValueError:
        return plain == stored
    return check_password(plain, stored)


__all__ = ["hash_password", "verify_password"]

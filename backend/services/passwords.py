"""Passwords and login tokens, using Python's standard library only.

A password is never stored. We store the result of scrypt, a deliberately slow function, together
with a random salt. A thief of the database would have to guess each password separately and slowly.
"""

import hashlib
import hmac
import secrets

COST, BLOCK, PARALLEL = 2**15, 8, 3  # about 32 MB of memory and a tenth of a second per try


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=COST, r=BLOCK, p=PARALLEL, maxmem=2**26, dklen=32
    )


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}:{_scrypt(password, salt).hex()}"


# Checked when an email is unknown, so that a wrong email takes as long as a wrong password.
_NOBODY = hash_password(secrets.token_hex(16))


def password_matches(password: str, stored: str | None) -> bool:
    salt, expected = (stored or _NOBODY).split(":")
    # compare_digest takes the same time wherever the first difference is.
    same = hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)), bytes.fromhex(expected))
    return same and stored is not None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_join_code() -> str:
    """Eight characters, without ones that look alike."""
    return "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(8))

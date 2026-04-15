import hashlib
import hmac

from olcs.config import settings


def hash_email(email: str) -> str:
    """HMAC-SHA256 hash of an email address. Deterministic for dedup."""
    normalized = email.strip().lower()
    return hmac.new(
        settings.hmac_secret_key.encode(),
        normalized.encode(),
        hashlib.sha256,
    ).hexdigest()


def hash_name(name: str) -> str:
    """SHA-256 hash of a name. One-way, no secret key."""
    return hashlib.sha256(name.encode()).hexdigest()


def mask_email(email: str) -> str:
    """Mask an email for display: j***@example.com."""
    local, _, domain = email.partition("@")
    return f"{local[0]}***@{domain}"

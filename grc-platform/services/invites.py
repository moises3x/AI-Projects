"""Single-use invite and portal-link tokens, plus account-lifecycle rules.

Tokens are generated once, shown once, and only their SHA-256 hash is
persisted — a database leak exposes no usable credentials.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

INVITE_VALIDITY_HOURS = 72
PORTAL_LINK_VALIDITY_HOURS = 168  # 7 days for vendor survey links
EMERGENCY_REVALIDATION_DAYS = 182  # semi-annual mandatory revalidation
MINIMUM_ACTIVE_ADMINS = 2


def generate_token() -> tuple[str, str]:
    """Return (cleartext_token, token_hash). The cleartext is never stored."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def invite_expiry(now: datetime | None = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    return now + timedelta(hours=INVITE_VALIDITY_HOURS)


def portal_link_expiry(now: datetime | None = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    return now + timedelta(hours=PORTAL_LINK_VALIDITY_HOURS)


def is_token_row_valid(row: dict, now: datetime | None = None) -> bool:
    """A token row (invite or portal link) is valid if unused and unexpired."""
    now = now or datetime.now(timezone.utc)
    return row.get("used_at") is None and row["expires_at"] > now


def emergency_revalidation_due(last_revalidated: datetime | None,
                               now: datetime | None = None) -> bool:
    if last_revalidated is None:
        return True
    now = now or datetime.now(timezone.utc)
    return (now - last_revalidated) > timedelta(days=EMERGENCY_REVALIDATION_DAYS)


def admin_shortage_warning(active_admin_count: int) -> str | None:
    """Persistent warning while the organization has fewer than two active
    (non-emergency) administrators — the admin-departure safeguard."""
    if active_admin_count >= MINIMUM_ACTIVE_ADMINS:
        return None
    if active_admin_count == 1:
        return (
            "⚠️ Apenas um administrador ativo. Se este colaborador sair, a "
            "organização perde a única conta privilegiada. Convide um segundo "
            "administrador."
        )
    return (
        "🚨 Nenhum administrador ativo. Utilize uma conta de emergência para "
        "restabelecer a administração e contacte o suporte."
    )


def generate_emergency_password() -> str:
    """Strong break-glass credential, displayed exactly once at issuance."""
    return secrets.token_urlsafe(24)

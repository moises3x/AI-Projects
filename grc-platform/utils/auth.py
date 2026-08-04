"""Authentication with bcrypt hashing, lockout, license validity, MFA state,
and break-glass detection (Domain 1 + account architecture).

There is no self-registration path anywhere in this module by design:
accounts are born from a signed contract (control-plane provisioning) or
from a single-use invite issued by the client's own administrator.
"""

from datetime import date, datetime, timezone

import bcrypt

from database.connection import system_transaction
from services.invites import hash_token, is_token_row_valid
from utils import audit

MAX_FAILED_ATTEMPTS = 5


def hash_password(plaintext: str) -> str:
    return bcrypt.hashpw(plaintext.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plaintext: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plaintext.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def authenticate(email: str, password: str) -> dict:
    """Return {'ok': True, 'user': row} or {'ok': False, 'reason': str}.

    Password check only — the caller must still enforce the TOTP step
    (unless the account is a break-glass emergency account) before marking
    the session authenticated.
    """
    with system_transaction() as cur:
        cur.execute(
            """
            SELECT u.user_id, u.tenant_id, u.email, u.password_hash, u.full_name,
                   u.role, u.failed_login_attempts, u.is_locked, u.is_active,
                   u.mfa_secret, u.mfa_enabled, u.is_emergency_account,
                   t.subscription_status, t.license_valid_until
            FROM users u
            JOIN tenants t ON t.tenant_id = u.tenant_id
            WHERE u.email = %s
            """,
            (email.strip().lower(),),
        )
        user = cur.fetchone()

        if user is None:
            return {"ok": False, "reason": "Credenciais inválidas."}
        if user["is_locked"]:
            return {"ok": False, "reason": "Conta bloqueada por tentativas falhadas. Contacte o administrador."}
        if not user["is_active"]:
            return {"ok": False, "reason": "Conta desativada."}
        if user["subscription_status"] == "Suspended":
            return {"ok": False, "reason": "Subscrição suspensa. Contacte a equipa comercial."}
        if user["license_valid_until"] and user["license_valid_until"] < date.today():
            return {"ok": False, "reason": "Licença expirada. Contacte a equipa comercial para renovação."}

        if not verify_password(password, user["password_hash"]):
            attempts = user["failed_login_attempts"] + 1
            cur.execute(
                "UPDATE users SET failed_login_attempts = %s, is_locked = %s WHERE user_id = %s",
                (attempts, attempts >= MAX_FAILED_ATTEMPTS, user["user_id"]),
            )
            return {"ok": False, "reason": "Credenciais inválidas."}

        cur.execute(
            "UPDATE users SET failed_login_attempts = 0 WHERE user_id = %s",
            (user["user_id"],),
        )

    return {"ok": True, "user": user}


def finalize_login(user: dict):
    """Audit the successful login; emergency-account use additionally raises
    an immediate alert to the control plane and to the client's own ledger."""
    if user["is_emergency_account"]:
        audit.log_action(
            user["tenant_id"], user["user_id"],
            f"EMERGENCY_ACCOUNT_LOGIN email={user['email']} — alerta imediato emitido",
        )
        with system_transaction() as cur:
            cur.execute(
                """
                INSERT INTO staff_notifications (tenant_id, severity, message)
                VALUES (%s, 'Critical', %s)
                """,
                (user["tenant_id"],
                 f"Conta de emergência utilizada: {user['email']} em "
                 f"{datetime.now(timezone.utc).isoformat()}"),
            )
    else:
        audit.log_action(user["tenant_id"], user["user_id"],
                         f"LOGIN_SUCCESS email={user['email']}")


def enable_mfa(user_id, secret: str):
    with system_transaction() as cur:
        cur.execute(
            "UPDATE users SET mfa_secret = %s, mfa_enabled = TRUE WHERE user_id = %s",
            (secret, user_id),
        )


def resolve_invite(token: str) -> dict | None:
    """Find a valid (unused, unexpired) invite by its cleartext token."""
    with system_transaction() as cur:
        cur.execute(
            "SELECT * FROM user_invites WHERE token_hash = %s",
            (hash_token(token),),
        )
        invite = cur.fetchone()
    if invite is None or not is_token_row_valid(invite):
        return None
    return invite


def activate_invited_user(invite: dict, full_name: str, password: str,
                          mfa_secret: str) -> dict:
    """Create the user from a single-use invite. MFA is already verified by
    the caller before this runs — the account is born with MFA enabled.
    Returns {'ok': bool, 'reason'?: str, 'user_id'?: uuid}."""
    with system_transaction() as cur:
        # Re-check single-use under the transaction to prevent a token race.
        cur.execute(
            "SELECT used_at, expires_at FROM user_invites WHERE invite_id = %s FOR UPDATE",
            (invite["invite_id"],),
        )
        current = cur.fetchone()
        if current is None or not is_token_row_valid(current):
            return {"ok": False, "reason": "Convite inválido, expirado ou já utilizado."}

        cur.execute(
            "SELECT max_user_allowance FROM tenants WHERE tenant_id = %s",
            (invite["tenant_id"],),
        )
        allowance = cur.fetchone()["max_user_allowance"]
        cur.execute(
            "SELECT COUNT(*) AS n FROM users WHERE tenant_id = %s AND is_active = TRUE",
            (invite["tenant_id"],),
        )
        if cur.fetchone()["n"] >= allowance:
            return {"ok": False,
                    "reason": "Limite de utilizadores da licença atingido. Contacte o administrador."}

        cur.execute(
            """
            INSERT INTO users (tenant_id, email, password_hash, full_name, role,
                               mfa_secret, mfa_enabled)
            VALUES (%s, %s, %s, %s, %s, %s, TRUE)
            RETURNING user_id
            """,
            (invite["tenant_id"], invite["email"].strip().lower(),
             hash_password(password), full_name.strip(), invite["role"], mfa_secret),
        )
        user_id = cur.fetchone()["user_id"]
        cur.execute(
            "UPDATE user_invites SET used_at = NOW() WHERE invite_id = %s",
            (invite["invite_id"],),
        )

    audit.log_action(invite["tenant_id"], user_id,
                     f"USER_ACTIVATED_FROM_INVITE email={invite['email']} role={invite['role']}")
    return {"ok": True, "user_id": user_id}

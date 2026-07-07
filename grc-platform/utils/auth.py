"""Authentication with bcrypt hashing, lockout, and audit trail (Domain 1)."""

import bcrypt

from database.connection import system_transaction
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

    Login runs outside tenant scope because the tenant is unknown until the
    email resolves; only the single matching user row is touched.
    """
    with system_transaction() as cur:
        cur.execute(
            """
            SELECT u.user_id, u.tenant_id, u.email, u.password_hash, u.full_name,
                   u.role, u.failed_login_attempts, u.is_locked, u.is_active,
                   t.subscription_status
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

    audit.log_action(user["tenant_id"], user["user_id"], f"LOGIN_SUCCESS email={user['email']}")
    return {"ok": True, "user": user}

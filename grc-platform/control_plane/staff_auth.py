"""Control-plane staff authentication — its own identity realm.

Staff accounts live in staff_users, entirely disjoint from client users;
no client SSO reaches this surface. Application baseline is password +
TOTP; the IP allowlist is enforced here, and physical-key (FIDO2) MFA is
expected additionally at the reverse proxy fronting admin.makelaelite.com.
"""

import ipaddress
import os

import bcrypt
import streamlit as st

from database.connection import system_transaction
from services import mfa


def client_ip() -> str | None:
    try:
        forwarded = st.context.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return st.context.headers.get("Remote-Addr")
    except Exception:
        return None


def ip_allowed() -> tuple[bool, str]:
    """Enforce ADMIN_IP_ALLOWLIST (comma-separated CIDRs). Unset means the
    perimeter is expected upstream — allowed, with a visible warning."""
    allowlist = os.environ.get("ADMIN_IP_ALLOWLIST", "").strip()
    if not allowlist:
        return True, "Lista de IP não configurada nesta instância — confirme o perímetro no proxy."
    address = client_ip()
    if address is None:
        return False, "Origem do pedido indeterminada — acesso recusado."
    try:
        ip = ipaddress.ip_address(address)
        for cidr in allowlist.split(","):
            if ip in ipaddress.ip_network(cidr.strip(), strict=False):
                return True, ""
    except ValueError:
        return False, "Configuração de allowlist inválida — acesso recusado."
    return False, f"Endereço {address} fora da lista autorizada."


def authenticate_staff(email: str, password: str) -> dict:
    with system_transaction() as cur:
        cur.execute(
            """
            SELECT staff_id, email, password_hash, full_name, role,
                   mfa_secret, mfa_enabled, is_active
            FROM staff_users WHERE email = %s
            """,
            (email.strip().lower(),),
        )
        staff = cur.fetchone()
    if staff is None or not staff["is_active"]:
        return {"ok": False, "reason": "Credenciais inválidas."}
    try:
        valid = bcrypt.checkpw(password.encode("utf-8"),
                               staff["password_hash"].encode("utf-8"))
    except ValueError:
        valid = False
    if not valid:
        return {"ok": False, "reason": "Credenciais inválidas."}
    return {"ok": True, "staff": staff}


def render_staff_login() -> dict | None:
    """Render the staff login flow; return the staff row once fully
    authenticated (password + TOTP), else None."""
    allowed, message = ip_allowed()
    if not allowed:
        st.error(f"Acesso restrito: {message}")
        st.stop()
    if message:
        st.warning(message)

    pending = st.session_state.get("pending_staff")
    if pending is None:
        with st.form("staff_login"):
            email = st.text_input("Correio eletrónico (equipa)")
            password = st.text_input("Palavra-passe", type="password")
            submitted = st.form_submit_button("Continuar", use_container_width=True)
        if submitted:
            result = authenticate_staff(email, password)
            if not result["ok"]:
                st.error(result["reason"])
            else:
                st.session_state.pending_staff = result["staff"]
                st.rerun()
        return None

    if not pending["mfa_enabled"]:
        if st.session_state.get("staff_mfa_secret") is None:
            st.session_state.staff_mfa_secret = mfa.generate_secret()
        secret = st.session_state.staff_mfa_secret
        st.warning("Primeira sessão: configure o segundo fator antes de continuar.")
        st.code(secret)
        st.caption(mfa.provisioning_uri(secret, pending["email"]))
        with st.form("staff_mfa_setup"):
            code = st.text_input("Código do autenticador")
            submitted = st.form_submit_button("Ativar MFA", use_container_width=True)
        if submitted and mfa.verify_code(secret, code):
            with system_transaction() as cur:
                cur.execute(
                    "UPDATE staff_users SET mfa_secret = %s, mfa_enabled = TRUE WHERE staff_id = %s",
                    (secret, pending["staff_id"]),
                )
            pending["mfa_enabled"] = True
            st.session_state.staff_mfa_secret = None
            st.session_state.staff_user = pending
            st.session_state.pending_staff = None
            st.rerun()
        elif submitted:
            st.error("Código incorreto.")
        return None

    with st.form("staff_totp"):
        code = st.text_input("Código do autenticador (TOTP)")
        submitted = st.form_submit_button("Entrar", use_container_width=True)
    if submitted:
        if mfa.verify_code(pending["mfa_secret"], code):
            st.session_state.staff_user = pending
            st.session_state.pending_staff = None
            st.rerun()
        else:
            st.error("Código incorreto.")
    return None

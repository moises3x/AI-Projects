"""Organization user management — Org_Admin only.

From here on it is the client's administrator, never the provider, who
invites their people. Also hosts the three safeguards: the two-admin rule,
emergency-account revalidation, and support-access approval with every
support action visible in the client's own audit ledger.
"""

from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from database.connection import system_transaction, tenant_transaction
from services.invites import (
    admin_shortage_warning,
    emergency_revalidation_due,
    generate_emergency_password,
    generate_token,
    invite_expiry,
)
from utils import audit, auth

INVITABLE_ROLES = ["Org_Admin", "CISO", "Asset_Manager", "OT_Engineer",
                   "Compliance_Officer", "CNC_Auditor"]


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Gestão de Utilizadores")

    _render_admin_shortage_banner(tenant_id)

    tab_team, tab_invites, tab_support, tab_emergency = st.tabs([
        "Equipa", "Convites", "Acesso de Suporte", "Contas de Emergência",
    ])
    with tab_team:
        _render_team(tenant_id)
    with tab_invites:
        _render_invites(tenant_id)
    with tab_support:
        _render_support_access(tenant_id)
    with tab_emergency:
        _render_emergency_accounts(tenant_id)


def count_active_admins(tenant_id) -> int:
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT COUNT(*) AS n FROM users
            WHERE tenant_id = %s AND role = 'Org_Admin'
              AND is_active = TRUE AND is_emergency_account = FALSE
            """,
            (tenant_id,),
        )
        return cur.fetchone()["n"]


def _render_admin_shortage_banner(tenant_id):
    warning = admin_shortage_warning(count_active_admins(tenant_id))
    if warning:
        st.warning(warning)


def _render_team(tenant_id):
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT user_id, email, full_name, role, is_active, mfa_enabled,
                   is_emergency_account
            FROM users WHERE tenant_id = %s AND is_emergency_account = FALSE
            ORDER BY role, email
            """,
            (tenant_id,),
        )
        team = cur.fetchall()
        cur.execute(
            "SELECT max_user_allowance FROM tenants WHERE tenant_id = %s", (tenant_id,)
        )
        allowance = cur.fetchone()["max_user_allowance"]

    active = sum(1 for u in team if u["is_active"])
    st.progress(min(active / max(allowance, 1), 1.0),
                text=f"Utilizadores ativos: {active} / {allowance} (licença)")
    st.dataframe(pd.DataFrame(team).drop(columns=["user_id", "is_emergency_account"]),
                 use_container_width=True, hide_index=True)

    deactivatable = [u for u in team if u["is_active"] and u["user_id"] != st.session_state.user_id]
    if not deactivatable:
        return
    target = st.selectbox("Desativar utilizador", deactivatable,
                          format_func=lambda u: f"{u['full_name']} ({u['email']})")
    if st.button("Desativar", use_container_width=True):
        if target["role"] == "Org_Admin" and count_active_admins(tenant_id) <= 1:
            st.error("Não é possível desativar o último administrador ativo.")
            return
        with tenant_transaction(tenant_id) as cur:
            cur.execute("UPDATE users SET is_active = FALSE WHERE user_id = %s",
                        (target["user_id"],))
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"USER_DEACTIVATED email={target['email']}")
        st.rerun()


def _render_invites(tenant_id):
    with st.form("invite_creation_form"):
        email = st.text_input("Correio eletrónico do colaborador")
        role = st.selectbox("Perfil", INVITABLE_ROLES)
        submitted = st.form_submit_button("Emitir Convite (uso único, 72 h)",
                                          use_container_width=True)
    if submitted:
        if not email.strip() or "@" not in email:
            st.error("Indique um correio eletrónico válido.")
        else:
            token, token_hash = generate_token()
            with system_transaction() as cur:
                cur.execute(
                    """
                    INSERT INTO user_invites
                        (tenant_id, email, role, token_hash, expires_at, invited_by_admin)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (tenant_id, email.strip().lower(), role, token_hash,
                     invite_expiry(), st.session_state.user_id),
                )
            audit.log_action(tenant_id, st.session_state.user_id,
                             f"INVITE_ISSUED email={email.strip().lower()} role={role}")
            st.success("Convite emitido. Transmita o código ao colaborador por canal seguro:")
            st.code(token)
            st.caption("O código só é apresentado esta vez; apenas o resumo fica registado.")

    with system_transaction() as cur:
        cur.execute(
            """
            SELECT email, role, expires_at, used_at, created_at
            FROM user_invites WHERE tenant_id = %s
            ORDER BY created_at DESC LIMIT 50
            """,
            (tenant_id,),
        )
        invites = cur.fetchall()
    if invites:
        st.subheader("Convites emitidos")
        st.dataframe(pd.DataFrame(invites), use_container_width=True, hide_index=True)


def _render_support_access(tenant_id):
    st.caption(
        "A equipa do fornecedor nunca tem acesso permanente: pede, o administrador "
        "aprova por tempo limitado, e cada ação fica no registo de auditoria da "
        "organização — visível abaixo."
    )
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT request_id, scope, reason, status, requested_at, expires_at
            FROM support_access_requests WHERE tenant_id = %s
            ORDER BY requested_at DESC LIMIT 50
            """,
            (tenant_id,),
        )
        requests = cur.fetchall()

    if not requests:
        st.info("Sem pedidos de acesso de suporte.")
    else:
        st.dataframe(pd.DataFrame(requests).drop(columns=["request_id"]),
                     use_container_width=True, hide_index=True)

    pending = [r for r in requests if r["status"] == "Pending"]
    if pending:
        request = st.selectbox(
            "Pedido pendente", pending,
            format_func=lambda r: f"{r['scope']} — {r['reason'][:60]}",
        )
        duration = st.select_slider("Duração do acesso (horas)",
                                    options=[2, 4, 8, 24, 48], value=4)
        col1, col2 = st.columns(2)
        if col1.button("Aprovar (temporário e com âmbito)", use_container_width=True):
            _decide_support_request(tenant_id, request, "Approved", duration)
        if col2.button("Recusar", use_container_width=True):
            _decide_support_request(tenant_id, request, "Denied", None)

    active = [r for r in requests if r["status"] == "Approved"
              and r["expires_at"] and r["expires_at"] > datetime.now(timezone.utc)]
    if active:
        grant = st.selectbox("Acessos ativos", active,
                             format_func=lambda r: f"{r['scope']} até {r['expires_at']:%d/%m %H:%M}")
        if st.button("Revogar imediatamente", use_container_width=True):
            with tenant_transaction(tenant_id) as cur:
                cur.execute(
                    "UPDATE support_access_requests SET status = 'Revoked' WHERE request_id = %s",
                    (grant["request_id"],),
                )
            audit.log_action(tenant_id, st.session_state.user_id,
                             f"SUPPORT_ACCESS_REVOKED request={grant['request_id']}")
            st.rerun()

    # Every support action is written to the client's own ledger.
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT action_performed, timestamp FROM immutable_audit_log
            WHERE tenant_id = %s AND action_performed LIKE 'SUPPORT_%%'
            ORDER BY timestamp DESC LIMIT 100
            """,
            (tenant_id,),
        )
        support_log = cur.fetchall()
    if support_log:
        st.subheader("Ações de suporte registadas")
        st.dataframe(pd.DataFrame(support_log), use_container_width=True, hide_index=True)


def _decide_support_request(tenant_id, request, decision, duration_hours):
    expires = (datetime.now(timezone.utc) + timedelta(hours=duration_hours)
               if decision == "Approved" else None)
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            UPDATE support_access_requests
            SET status = %s, decided_by = %s, decided_at = NOW(), expires_at = %s
            WHERE request_id = %s
            """,
            (decision, st.session_state.user_id, expires, request["request_id"]),
        )
    audit.log_action(tenant_id, st.session_state.user_id,
                     f"SUPPORT_ACCESS_{decision.upper()} request={request['request_id']} "
                     f"scope={request['scope']} horas={duration_hours or 0}")
    st.rerun()


def _render_emergency_accounts(tenant_id):
    st.caption(
        "Se o IdP da organização falhar, estas duas contas locais garantem o "
        "acesso — incluindo durante um incidente. Cada utilização gera alerta "
        "imediato; a credencial exige revalidação semestral."
    )
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT user_id, email, emergency_revalidated_at, is_active
            FROM users
            WHERE tenant_id = %s AND is_emergency_account = TRUE
            ORDER BY email
            """,
            (tenant_id,),
        )
        accounts = cur.fetchall()
        cur.execute(
            """
            SELECT action_performed, timestamp FROM immutable_audit_log
            WHERE tenant_id = %s AND action_performed LIKE 'EMERGENCY_ACCOUNT_LOGIN%%'
            ORDER BY timestamp DESC LIMIT 10
            """,
            (tenant_id,),
        )
        usage_log = cur.fetchall()

    if not accounts:
        st.error("Nenhuma conta de emergência aprovisionada — contacte o suporte.")
        return

    for account in accounts:
        due = emergency_revalidation_due(account["emergency_revalidated_at"])
        col1, col2, col3 = st.columns([3, 2, 2])
        col1.write(f"**{account['email']}**")
        col2.write("🔴 Revalidação em atraso" if due else "🟢 Revalidada")
        if col3.button("Revalidar credencial", key=f"reval_{account['user_id']}"):
            new_password = generate_emergency_password()
            with system_transaction() as cur:
                cur.execute(
                    """
                    UPDATE users SET password_hash = %s, emergency_revalidated_at = NOW()
                    WHERE user_id = %s
                    """,
                    (auth.hash_password(new_password), account["user_id"]),
                )
            audit.log_action(tenant_id, st.session_state.user_id,
                             f"EMERGENCY_ACCOUNT_REVALIDATED email={account['email']}")
            st.success(f"Nova credencial de {account['email']} — guarde-a em cofre físico:")
            st.code(new_password)
            st.caption("Apresentada apenas esta vez.")

    if usage_log:
        st.subheader("Utilizações recentes")
        st.dataframe(pd.DataFrame(usage_log), use_container_width=True, hide_index=True)

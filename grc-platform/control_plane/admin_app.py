"""Control plane / CRM — admin.makelaelite.com.

Separate application, separate identity realm, separate session scope.
Run independently from the client app (never on the client's domain):

    streamlit run control_plane/admin_app.py --server.port 8600

Surfaces: commercial CRM (nothing provisioned before a signed contract),
organization provisioning (signed license + single first-admin invite +
two break-glass accounts), alert inbox, and the scoped support console
whose every action lands in the client's own audit ledger.
"""

import os
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import streamlit as st

from control_plane.staff_auth import render_staff_login
from database.connection import system_transaction
from services.invites import (
    generate_emergency_password,
    generate_token,
    invite_expiry,
)
from services.license_signing import sign_license
from utils import audit, auth

st.set_page_config(page_title="Plano de Controlo — GRC Angola", page_icon="🗝️",
                   layout="wide")

PIPELINE_STAGES = ["Contacto", "Qualificacao", "Proposta", "Contrato_Assinado", "Perdido"]
MODULE_CHOICES = ["core", "risk", "compliance", "tprm", "telemetry", "ai_assistant", "incidents"]

# Read-only queries the support console may run under an approved grant.
SUPPORT_QUERIES = {
    "Resumo de riscos": "SELECT title, status, aoa_financial_exposure FROM risk_register WHERE tenant_id = %s ORDER BY aoa_financial_exposure DESC LIMIT 50",
    "Contagem de ativos por nível Purdue": "SELECT purdue_level, COUNT(*) FROM asset_inventory WHERE tenant_id = %s GROUP BY purdue_level ORDER BY purdue_level",
    "Alertas de telemetria pendentes": "SELECT source_vendor, severity_level, created_at FROM telemetry_alerts WHERE tenant_id = %s AND is_processed = FALSE ORDER BY created_at DESC LIMIT 50",
}


def main():
    if "staff_user" not in st.session_state:
        st.session_state.staff_user = None

    if st.session_state.staff_user is None:
        st.title("🗝️ Plano de Controlo")
        st.caption(
            "Superfície reservada à equipa do fornecedor. Realm de identidade "
            "próprio — nenhuma sessão é partilhada com aplicações de cliente."
        )
        render_staff_login()
        return

    staff = st.session_state.staff_user
    with st.sidebar:
        st.markdown("### Plano de Controlo")
        st.caption(f"{staff['full_name']} · {staff['role']}")
        page = st.radio("Área", ["CRM Comercial", "Aprovisionamento", "Organizações",
                                 "Consola de Suporte", "Notificações"])
        if st.button("Terminar Sessão", use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()

    if page == "CRM Comercial":
        render_crm(staff)
    elif page == "Aprovisionamento":
        render_provisioning(staff)
    elif page == "Organizações":
        render_organizations()
    elif page == "Consola de Suporte":
        render_support_console(staff)
    else:
        render_notifications()


def render_crm(staff):
    st.title("CRM Comercial")
    st.caption("Nada é aprovisionado antes de 'Contrato_Assinado'.")

    with st.expander("Novo contacto (pedido de demonstração)"):
        with st.form("crm_new_contact"):
            company = st.text_input("Empresa")
            name = st.text_input("Nome do contacto")
            email = st.text_input("Correio eletrónico")
            phone = st.text_input("Telefone")
            sector = st.selectbox("Sector", ["Petróleo e Gás", "Energia", "Água",
                                             "Telecomunicações", "Banca", "Transportes", "Outro"])
            notes = st.text_area("Notas")
            submitted = st.form_submit_button("Registar Contacto")
        if submitted and company.strip() and name.strip():
            with system_transaction() as cur:
                cur.execute(
                    """
                    INSERT INTO crm_contacts (company_name, contact_name, email, phone, sector, notes)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (company.strip(), name.strip(), email.strip(), phone.strip(), sector, notes),
                )
            st.success("Contacto registado na fase 'Contacto'.")

    with system_transaction() as cur:
        cur.execute(
            """
            SELECT contact_id, company_name, contact_name, email, sector,
                   pipeline_stage, provisioned_tenant_id, created_at
            FROM crm_contacts ORDER BY created_at DESC LIMIT 100
            """
        )
        contacts = cur.fetchall()
    if not contacts:
        st.info("Sem contactos no CRM.")
        return

    st.dataframe(
        pd.DataFrame(contacts).drop(columns=["contact_id", "provisioned_tenant_id"]),
        use_container_width=True, hide_index=True,
    )

    updatable = [c for c in contacts if c["provisioned_tenant_id"] is None]
    if updatable:
        contact = st.selectbox("Contacto", updatable,
                               format_func=lambda c: f"{c['company_name']} [{c['pipeline_stage']}]")
        stage = st.selectbox("Nova fase", PIPELINE_STAGES,
                             index=PIPELINE_STAGES.index(contact["pipeline_stage"]))
        if st.button("Atualizar Fase", use_container_width=True):
            with system_transaction() as cur:
                cur.execute(
                    "UPDATE crm_contacts SET pipeline_stage = %s, updated_at = NOW() WHERE contact_id = %s",
                    (stage, contact["contact_id"]),
                )
            st.rerun()


def render_provisioning(staff):
    st.title("Aprovisionamento de Organização")

    with system_transaction() as cur:
        cur.execute(
            """
            SELECT contact_id, company_name, contact_name, email FROM crm_contacts
            WHERE pipeline_stage = 'Contrato_Assinado' AND provisioned_tenant_id IS NULL
            ORDER BY company_name
            """
        )
        eligible = cur.fetchall()

    if not eligible:
        st.info("Nenhum contrato assinado por aprovisionar. (Só contratos assinados chegam aqui.)")
        return

    contact = st.selectbox("Contrato assinado", eligible,
                           format_func=lambda c: f"{c['company_name']} ({c['contact_name']})")

    with st.form("provisioning_form"):
        company_name = st.text_input("Designação social", value=contact["company_name"])
        nif = st.text_input("NIF")
        col1, col2, col3 = st.columns(3)
        deployment = col1.selectbox("Perfil de implantação", ["SaaS", "Sovereign"])
        region = col2.selectbox("Região de dados", ["Angola-Luanda", "Angola-Soberana", "EU-West"])
        tier = col3.selectbox("Escalão", ["Standard", "Professional", "Enterprise_Deepwater"])
        modules = st.multiselect("Módulos contratados", MODULE_CHOICES, default=["core"])
        col4, col5, col6 = st.columns(3)
        max_users = col4.number_input("Limite de utilizadores", min_value=2, value=25)
        max_assets = col5.number_input("Limite de instalações/ativos", min_value=10, value=250)
        support_tier = col6.selectbox("Nível de suporte", ["Standard", "Premium", "Mission_Critical"])
        col7, col8 = st.columns(2)
        valid_from = col7.date_input("Vigência — início", value=date.today())
        valid_until = col8.date_input("Vigência — fim", value=date.today() + timedelta(days=365))
        admin_email = st.text_input("Correio do primeiro administrador (único convite emitido pelo fornecedor)")
        submitted = st.form_submit_button("Emitir Licença e Provisionar", use_container_width=True)

    if not submitted:
        return
    if not nif.strip() or not admin_email.strip() or "@" not in admin_email:
        st.error("NIF e correio do administrador são obrigatórios.")
        return
    if valid_until <= valid_from:
        st.error("A vigência final tem de ser posterior ao início.")
        return

    private_key = os.environ.get("LICENSE_SIGNING_PRIVATE_KEY", "")
    license_payload = {
        "company_name": company_name.strip(), "nif": nif.strip(),
        "deployment_profile": deployment, "data_region": region,
        "licensing_tier": tier, "modules": sorted(modules),
        "max_users": int(max_users), "max_assets": int(max_assets),
        "valid_from": valid_from, "valid_until": valid_until,
        "support_tier": support_tier,
    }
    signature = sign_license(license_payload, private_key) if private_key else ""
    if not signature:
        st.warning("LICENSE_SIGNING_PRIVATE_KEY não configurada — licença emitida SEM assinatura.")

    invite_token, invite_hash = generate_token()
    emergency_credentials = []

    with system_transaction() as cur:
        cur.execute(
            """
            INSERT INTO tenants
                (company_name, angolan_tax_id_nif, licensing_tier, max_asset_allowance,
                 deployment_profile, data_region, contracted_modules, max_user_allowance,
                 license_valid_from, license_valid_until, support_tier, license_signature,
                 currency_preference)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'AOA')
            RETURNING tenant_id
            """,
            (company_name.strip(), nif.strip(), tier, int(max_assets), deployment,
             region, ",".join(sorted(modules)), int(max_users), valid_from,
             valid_until, support_tier, signature),
        )
        tenant_id = cur.fetchone()["tenant_id"]

        # The single first-admin invite. From here on, only the client's
        # administrator creates users — never the provider.
        cur.execute(
            """
            INSERT INTO user_invites (tenant_id, email, role, token_hash, expires_at, invited_by_staff)
            VALUES (%s, %s, 'Org_Admin', %s, %s, %s)
            """,
            (tenant_id, admin_email.strip().lower(), invite_hash, invite_expiry(),
             staff["staff_id"]),
        )

        # Two break-glass accounts, credential shown exactly once.
        for index in (1, 2):
            password = generate_emergency_password()
            account_email = f"emergencia{index}@{nif.strip().lower()}.breakglass.local"
            cur.execute(
                """
                INSERT INTO users (tenant_id, email, password_hash, full_name, role,
                                   is_emergency_account, emergency_revalidated_at, mfa_enabled)
                VALUES (%s, %s, %s, %s, 'Org_Admin', TRUE, NOW(), FALSE)
                """,
                (tenant_id, account_email, auth.hash_password(password),
                 f"Conta de Emergência {index}"),
            )
            emergency_credentials.append((account_email, password))

        cur.execute(
            "UPDATE crm_contacts SET provisioned_tenant_id = %s, updated_at = NOW() WHERE contact_id = %s",
            (tenant_id, contact["contact_id"]),
        )

    audit.log_action(tenant_id, staff["staff_id"],
                     f"TENANT_PROVISIONED company={company_name.strip()} por={staff['email']}")

    st.success(f"Organização provisionada (tenant {tenant_id}).")
    st.markdown("**Convite do primeiro administrador** — transmitir por correio; uso único, 72 h:")
    st.code(invite_token)
    st.markdown("**Contas de emergência** — entregar ao cliente para cofre físico (apresentadas apenas agora):")
    for account_email, password in emergency_credentials:
        st.code(f"{account_email}  →  {password}")


def render_organizations():
    st.title("Organizações Licenciadas")
    with system_transaction() as cur:
        cur.execute(
            """
            SELECT company_name, angolan_tax_id_nif, licensing_tier, deployment_profile,
                   data_region, subscription_status, license_valid_until, support_tier
            FROM tenants ORDER BY company_name
            """
        )
        tenants = cur.fetchall()
    if not tenants:
        st.info("Nenhuma organização provisionada.")
        return
    st.dataframe(pd.DataFrame(tenants), use_container_width=True, hide_index=True)
    expiring = [t for t in tenants if t["license_valid_until"]
                and t["license_valid_until"] <= date.today() + timedelta(days=60)]
    for tenant in expiring:
        st.warning(f"Licença de **{tenant['company_name']}** expira em {tenant['license_valid_until']}.")


def render_support_console(staff):
    st.title("Consola de Suporte")
    st.caption(
        "Sem acesso permanente: pedidos aprovados pelo administrador do cliente, "
        "temporários e com âmbito. Cada consulta fica no registo de auditoria do "
        "cliente, visível a ele."
    )

    with system_transaction() as cur:
        cur.execute("SELECT tenant_id, company_name FROM tenants ORDER BY company_name")
        tenants = cur.fetchall()
    if not tenants:
        st.info("Sem organizações.")
        return
    tenant = st.selectbox("Organização", tenants, format_func=lambda t: t["company_name"])

    with st.form("support_request_form"):
        scope = st.selectbox("Âmbito pedido", list(SUPPORT_QUERIES))
        reason = st.text_area("Justificação (visível ao cliente)")
        submitted = st.form_submit_button("Pedir Acesso ao Administrador do Cliente")
    if submitted and reason.strip():
        with system_transaction() as cur:
            cur.execute(
                """
                INSERT INTO support_access_requests (tenant_id, staff_id, scope, reason)
                VALUES (%s, %s, %s, %s)
                """,
                (tenant["tenant_id"], staff["staff_id"], scope, reason.strip()),
            )
        st.success("Pedido submetido — aguarda aprovação do administrador do cliente.")

    with system_transaction() as cur:
        cur.execute(
            """
            SELECT request_id, scope, status, expires_at FROM support_access_requests
            WHERE tenant_id = %s AND staff_id = %s ORDER BY requested_at DESC LIMIT 20
            """,
            (tenant["tenant_id"], staff["staff_id"]),
        )
        my_requests = cur.fetchall()
    if my_requests:
        st.dataframe(pd.DataFrame(my_requests).drop(columns=["request_id"]),
                     use_container_width=True, hide_index=True)

    active = [r for r in my_requests if r["status"] == "Approved"
              and r["expires_at"] and r["expires_at"] > datetime.now(timezone.utc)]
    if not active:
        st.info("Sem acesso ativo a esta organização.")
        return

    grant = active[0]
    if grant["scope"] not in SUPPORT_QUERIES:
        st.error("Âmbito aprovado desconhecido.")
        return
    st.success(f"Acesso ativo: '{grant['scope']}' até {grant['expires_at']:%d/%m %H:%M}.")
    if st.button("Executar Consulta Autorizada", use_container_width=True):
        with system_transaction() as cur:
            cur.execute(SUPPORT_QUERIES[grant["scope"]], (tenant["tenant_id"],))
            rows = cur.fetchall()
        # The client sees this in their own ledger and support panel.
        audit.log_action(tenant["tenant_id"], staff["staff_id"],
                         f"SUPPORT_QUERY_EXECUTED scope={grant['scope']} por={staff['email']}")
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def render_notifications():
    st.title("Notificações")
    with system_transaction() as cur:
        cur.execute(
            """
            SELECT notification_id, tenant_id, severity, message, created_at
            FROM staff_notifications WHERE acknowledged = FALSE
            ORDER BY created_at DESC LIMIT 100
            """
        )
        notifications = cur.fetchall()
    if not notifications:
        st.success("Sem notificações por reconhecer.")
        return
    for note in notifications:
        icon = {"Critical": "🚨", "Warning": "⚠️", "Info": "ℹ️"}[note["severity"]]
        col1, col2 = st.columns([5, 1])
        col1.markdown(f"{icon} {note['message']}  \n*{note['created_at']:%d/%m/%Y %H:%M}*")
        if col2.button("Reconhecer", key=f"ack_{note['notification_id']}"):
            with system_transaction() as cur:
                cur.execute(
                    "UPDATE staff_notifications SET acknowledged = TRUE WHERE notification_id = %s",
                    (note["notification_id"],),
                )
            st.rerun()


if __name__ == "__main__":
    main()
else:
    main()

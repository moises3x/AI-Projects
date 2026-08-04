"""Third-Party & Supply Chain (TPRM) portal with the Angolanização local
content tracker (Domain 6)."""

import os

import pandas as pd
import streamlit as st

from database.connection import system_transaction, tenant_transaction
from services.invites import generate_token, portal_link_expiry
from utils import audit


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Portal de Fornecedores (TPRM)")

    tab_list, tab_new, tab_links, tab_local = st.tabs(
        ["Avaliações", "Nova Avaliação", "Ligações de Portal", "Angolanização"]
    )
    with tab_list:
        _render_assessments(tenant_id)
    with tab_new:
        _render_creation_form(tenant_id)
    with tab_links:
        _render_portal_links(tenant_id)
    with tab_local:
        _render_angolanizacao(tenant_id)


def _render_portal_links(tenant_id):
    """Third-party surface: vendors answer their assigned survey through a
    single-use, time-boxed link on portal.makelaelite.com — they never get
    an application account nor sight of the operator's infrastructure."""
    st.caption(
        "Cada ligação é de uso único, expira em 7 dias e dá acesso apenas ao "
        "inquérito atribuído — nunca à aplicação."
    )
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT assessment_id, vendor_name, assessment_status
            FROM vendor_assessments WHERE tenant_id = %s ORDER BY vendor_name
            """,
            (tenant_id,),
        )
        assessments = cur.fetchall()
    if not assessments:
        st.info("Crie uma avaliação antes de emitir ligações.")
        return

    assessment = st.selectbox(
        "Avaliação", assessments,
        format_func=lambda a: f"{a['vendor_name']} [{a['assessment_status']}]",
    )
    if st.button("Emitir Ligação Temporária", use_container_width=True):
        token, token_hash = generate_token()
        with system_transaction() as cur:
            cur.execute(
                """
                INSERT INTO vendor_portal_links (tenant_id, assessment_id, token_hash, expires_at)
                VALUES (%s, %s, %s, %s)
                """,
                (tenant_id, assessment["assessment_id"], token_hash, portal_link_expiry()),
            )
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"PORTAL_LINK_ISSUED vendor={assessment['vendor_name']}")
        base_url = os.environ.get("PORTAL_BASE_URL", "https://portal.makelaelite.com")
        st.success("Transmita esta ligação ao fornecedor (apresentada apenas uma vez):")
        st.code(f"{base_url}/?token={token}")


def _render_assessments(tenant_id):
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT vendor_name, angolan_nif, remote_access_granted, compliance_score,
                   angolanizacao_percentage, assessment_status, last_audit_date
            FROM vendor_assessments WHERE tenant_id = %s ORDER BY vendor_name
            """,
            (tenant_id,),
        )
        rows = cur.fetchall()
    if not rows:
        st.info("Nenhuma avaliação de fornecedor registada.")
        return
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    remote = [r for r in rows if r["remote_access_granted"]]
    if remote:
        st.warning(
            f"{len(remote)} fornecedor(es) com acesso remoto ativo — confirme que o "
            "acesso está limitado aos inquéritos atribuídos e nunca ao mapa da rede interna."
        )


def _render_creation_form(tenant_id):
    with st.form("vendor_form"):
        vendor_name = st.text_input("Designação do Fornecedor")
        nif = st.text_input("NIF Angolano")
        remote_access = st.checkbox("Acesso remoto concedido")
        compliance_score = st.slider("Pontuação de conformidade", 0.0, 100.0, 0.0, 0.5)
        last_audit = st.date_input("Data da última auditoria")
        submitted = st.form_submit_button("Registar Avaliação", use_container_width=True)

    if not submitted:
        return
    if not vendor_name.strip() or not nif.strip():
        st.error("Designação e NIF são obrigatórios.")
        return

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            INSERT INTO vendor_assessments
                (tenant_id, vendor_name, angolan_nif, remote_access_granted,
                 compliance_score, assessment_status, last_audit_date)
            VALUES (%s, %s, %s, %s, %s, 'Pending', %s)
            """,
            (tenant_id, vendor_name.strip(), nif.strip(), remote_access,
             compliance_score, last_audit),
        )
    audit.log_action(tenant_id, st.session_state.user_id,
                     f"VENDOR_ASSESSMENT_CREATED vendor={vendor_name.strip()}")
    st.success("Avaliação registada.")


def _render_angolanizacao(tenant_id):
    """Local content metric for MIREMPET reviews: certified Angolan engineers
    vs international staff on a maintenance contract."""
    st.caption("Métricas de conteúdo local para revisões do MIREMPET.")

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            "SELECT assessment_id, vendor_name, angolanizacao_percentage "
            "FROM vendor_assessments WHERE tenant_id = %s ORDER BY vendor_name",
            (tenant_id,),
        )
        vendors = cur.fetchall()

    if not vendors:
        st.info("Registe fornecedores para acompanhar a Angolanização.")
        return

    vendor = st.selectbox("Fornecedor", vendors, format_func=lambda v: v["vendor_name"])
    col1, col2 = st.columns(2)
    angolan_staff = col1.number_input("Engenheiros angolanos certificados", min_value=0, value=0)
    international_staff = col2.number_input("Pessoal internacional", min_value=0, value=0)

    total = angolan_staff + international_staff
    percentage = (angolan_staff / total * 100.0) if total else 0.0
    st.metric("Percentagem de Angolanização", f"{percentage:.1f}%")

    if st.button("Guardar Métrica", use_container_width=True):
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                "UPDATE vendor_assessments SET angolanizacao_percentage = %s WHERE assessment_id = %s",
                (round(percentage, 2), vendor["assessment_id"]),
            )
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"ANGOLANIZACAO_UPDATED vendor={vendor['vendor_name']} pct={percentage:.1f}")
        st.success("Métrica de conteúdo local atualizada.")

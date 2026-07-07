"""Dynamic Risk Register (Domain 3) with tri-impact quantification and the
Dual-Signoff (four-eyes) gate for Purdue 0-2 mitigations (Domain 1)."""

import secrets

import pandas as pd
import streamlit as st

from database.connection import tenant_transaction
from services.risk_engine import (
    calculate_financial_exposure,
    downtime_loss_index,
    estimate_regulatory_penalty,
    requires_four_eyes_approval,
)
from utils import audit

IMPACT_HELP = {
    "operational": "1 = sem impacto na extração · 5 = paragem total da instalação/bloco",
    "safety": "1 = sem risco de lesões · 5 = alta probabilidade de incidente crítico ou perda de vidas",
    "environmental": "1 = fuga contida em recinto · 5 = derrame offshore de grande escala",
}


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Registo de Riscos")

    tab_register, tab_new, tab_downtime = st.tabs(
        ["Riscos Ativos", "Identificar Risco", "Índice de Perda por Paragem"]
    )
    with tab_register:
        _render_register(tenant_id)
    with tab_new:
        _render_creation_form(tenant_id)
    with tab_downtime:
        _render_downtime_index()


def _render_register(tenant_id):
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT r.risk_id, r.title, r.likelihood, r.impact_operational,
                   r.impact_safety, r.impact_environmental,
                   r.aoa_financial_exposure, r.status,
                   a.asset_tag, a.purdue_level
            FROM risk_register r
            LEFT JOIN asset_inventory a ON a.asset_id = r.linked_asset_id
            WHERE r.tenant_id = %s
            ORDER BY r.aoa_financial_exposure DESC
            """,
            (tenant_id,),
        )
        risks = cur.fetchall()

    if not risks:
        st.info("Nenhum risco registado.")
        return

    frame = pd.DataFrame(risks).drop(columns=["risk_id"])
    st.dataframe(frame, use_container_width=True, hide_index=True)

    # Four-eyes queue: SCADA (Purdue 0-2) mitigations awaiting CISO countersign.
    pending = [r for r in risks if r["status"] == "Under_MOC_Review"]
    if pending:
        st.subheader("Aprovações Pendentes (Dupla Assinatura)")
        for risk in pending:
            col1, col2 = st.columns([4, 1])
            col1.write(
                f"**{risk['title']}** — ativo {risk['asset_tag'] or 'N/D'} "
                f"(Purdue {risk['purdue_level'] if risk['purdue_level'] is not None else 'N/D'})"
            )
            if st.session_state.user_role == "CISO":
                if col2.button("Aprovar", key=f"approve_{risk['risk_id']}"):
                    _approve_mitigation(tenant_id, risk)
            else:
                col2.caption("Aguarda CISO")


def _approve_mitigation(tenant_id, risk):
    verification_token = secrets.token_hex(8)
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            "UPDATE risk_register SET status = 'Mitigated', updated_at = NOW() WHERE risk_id = %s",
            (risk["risk_id"],),
        )
    st.session_state.pending_four_eyes_id = None
    audit.log_action(
        tenant_id, st.session_state.user_id,
        f"FOUR_EYES_APPROVAL risk_id={risk['risk_id']} token={verification_token}",
    )
    st.success(f"Mitigação aprovada pelo CISO (token de verificação {verification_token}).")
    st.rerun()


def _render_creation_form(tenant_id):
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            "SELECT asset_id, asset_tag, asset_name, purdue_level FROM asset_inventory "
            "WHERE tenant_id = %s ORDER BY asset_tag",
            (tenant_id,),
        )
        assets = cur.fetchall()

    with st.form("risk_creation_form"):
        title = st.text_input("Título do Risco")
        description = st.text_area("Descrição")
        linked_asset = st.selectbox(
            "Ativo Associado", options=[None] + assets,
            format_func=lambda a: "— Nenhum —" if a is None else f"{a['asset_tag']} · {a['asset_name']}",
        )
        likelihood = st.select_slider("Probabilidade", options=[1, 2, 3, 4, 5], value=3)
        col1, col2, col3 = st.columns(3)
        impact_op = col1.select_slider("Impacto Operacional", options=[1, 2, 3, 4, 5],
                                       value=3, help=IMPACT_HELP["operational"])
        impact_safety = col2.select_slider("Impacto de Segurança", options=[1, 2, 3, 4, 5],
                                           value=3, help=IMPACT_HELP["safety"])
        impact_env = col3.select_slider("Impacto Ambiental", options=[1, 2, 3, 4, 5],
                                        value=2, help=IMPACT_HELP["environmental"])
        exposes_pii = st.checkbox(
            "A vulnerabilidade expõe dados pessoais (ex.: registos de contratados)?"
        )
        mark_mitigated = st.checkbox("Registar já como mitigado (sujeito a dupla assinatura em SCADA)")
        submitted = st.form_submit_button("Registar Risco", use_container_width=True)

    exposure = calculate_financial_exposure(likelihood, impact_op, impact_safety, impact_env)
    st.metric("Exposição Financeira Estimada", f"{exposure:,.2f} Kz")

    if not submitted:
        return
    if not title.strip() or not description.strip():
        st.error("Título e descrição são obrigatórios.")
        return

    # Dual-Signoff Gate: mitigations touching Purdue 0-2 stay locked as
    # Under_MOC_Review until a CISO countersigns.
    purdue_level = linked_asset["purdue_level"] if linked_asset else None
    if mark_mitigated and requires_four_eyes_approval(purdue_level):
        status = "Under_MOC_Review"
    elif mark_mitigated:
        status = "Mitigated"
    else:
        status = "Identified"

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            INSERT INTO risk_register
                (tenant_id, title, description, linked_asset_id, likelihood,
                 impact_operational, impact_safety, impact_environmental, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING risk_id
            """,
            (tenant_id, title.strip(), description.strip(),
             linked_asset["asset_id"] if linked_asset else None,
             likelihood, impact_op, impact_safety, impact_env, status),
        )
        risk_id = cur.fetchone()["risk_id"]

    if status == "Under_MOC_Review":
        st.session_state.pending_four_eyes_id = str(risk_id)

    audit.log_action(tenant_id, st.session_state.user_id,
                     f"RISK_CREATED risk_id={risk_id} status={status}")
    st.success(f"Risco registado com estado '{status}'.")

    penalty = estimate_regulatory_penalty(exposes_pii)
    if penalty:
        low, high = penalty["fine_range_aoa"]
        st.warning(
            f"{penalty['flag']} Enquadramento: {penalty['framework']}. "
            f"Coimas estatutárias de referência: {low:,.0f} a {high:,.0f} Kz."
        )
    if status == "Under_MOC_Review":
        st.info("Mitigação em dispositivo SCADA (Purdue 0-2): bloqueada até contra-assinatura do CISO.")


def _render_downtime_index():
    st.caption(
        "Preço Brent atualizado diariamente por tarefa agendada; conversão pela "
        "taxa de referência do Banco Nacional de Angola (BNA)."
    )
    capacity = st.number_input("Capacidade diária da instalação (barris/dia)",
                               min_value=0.0, value=150_000.0, step=1000.0)
    downtime = st.number_input("Horas de paragem estimadas", min_value=0.0, value=24.0, step=1.0)
    if st.button("Calcular Perda", use_container_width=True):
        result = downtime_loss_index(capacity, downtime)
        col1, col2, col3 = st.columns(3)
        col1.metric("Barris perdidos", f"{result['lost_barrels']:,.0f}")
        col2.metric("Perda (USD)", f"${result['loss_usd']:,.2f}")
        col3.metric("Perda (AOA)", f"{result['loss_aoa']:,.2f} Kz")
        st.caption(f"Brent: ${result['brent_usd']:.2f}/bbl · Taxa BNA: {result['bna_rate']:.2f} Kz/USD")

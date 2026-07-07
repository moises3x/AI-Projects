"""Engineering Management of Change workflow (Domain 5 schema)."""

import pandas as pd
import streamlit as st

from database.connection import tenant_transaction
from utils import audit

STATUS_FLOW = {
    "Draft": "Pending_OT_Signoff",
    "Pending_OT_Signoff": "Approved_For_Execution",
    "Approved_For_Execution": "Executed",
    "Executed": "Closed",
}
ADVANCE_ROLES = {
    "Pending_OT_Signoff": {"OT_Engineer", "CISO"},
    "Approved_For_Execution": {"CISO"},
    "Executed": {"OT_Engineer", "Asset_Manager", "CISO"},
    "Closed": {"CISO", "Compliance_Officer"},
}


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Gestão de Mudanças (MOC)")

    tab_board, tab_new = st.tabs(["Quadro de Tickets", "Novo Ticket"])
    with tab_board:
        _render_board(tenant_id)
    with tab_new:
        _render_creation_form(tenant_id)


def _render_board(tenant_id):
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT moc_id, ticket_reference, title, safety_impact_evaluated,
                   estimated_downtime_hours, planned_start, planned_end, status
            FROM moc_tickets WHERE tenant_id = %s ORDER BY created_at DESC
            """,
            (tenant_id,),
        )
        tickets = cur.fetchall()

    if not tickets:
        st.info("Nenhum ticket MOC registado.")
        return

    st.dataframe(pd.DataFrame(tickets).drop(columns=["moc_id"]),
                 use_container_width=True, hide_index=True)

    open_tickets = [t for t in tickets if t["status"] in STATUS_FLOW]
    if not open_tickets:
        return

    st.subheader("Avançar Estado")
    ticket = st.selectbox(
        "Ticket", open_tickets,
        format_func=lambda t: f"{t['ticket_reference']} · {t['title']} [{t['status']}]",
    )
    next_status = STATUS_FLOW[ticket["status"]]
    allowed_roles = ADVANCE_ROLES[next_status]
    if st.session_state.user_role not in allowed_roles:
        st.caption(f"Transição para '{next_status}' reservada a: {', '.join(sorted(allowed_roles))}.")
        return

    if next_status == "Approved_For_Execution" and not ticket["safety_impact_evaluated"]:
        st.error("Aprovação bloqueada: a avaliação de impacto de segurança ainda não foi concluída.")
        return

    if st.button(f"Avançar para '{next_status}'", use_container_width=True):
        with tenant_transaction(tenant_id) as cur:
            approved_by = st.session_state.user_id if next_status == "Approved_For_Execution" else None
            if approved_by:
                cur.execute(
                    "UPDATE moc_tickets SET status = %s, approved_by = %s WHERE moc_id = %s",
                    (next_status, approved_by, ticket["moc_id"]),
                )
            else:
                cur.execute(
                    "UPDATE moc_tickets SET status = %s WHERE moc_id = %s",
                    (next_status, ticket["moc_id"]),
                )
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"MOC_STATUS_CHANGE ref={ticket['ticket_reference']} to={next_status}")
        st.success(f"Ticket {ticket['ticket_reference']} avançado para '{next_status}'.")
        st.rerun()


def _render_creation_form(tenant_id):
    with st.form("moc_creation_form"):
        reference = st.text_input("Referência do Ticket (ex.: MOC-2026-014)")
        title = st.text_input("Título da Mudança")
        safety_evaluated = st.checkbox("Impacto de segurança avaliado")
        downtime = st.number_input("Paragem estimada (horas)", min_value=0, value=0)
        col1, col2 = st.columns(2)
        planned_start = col1.date_input("Início planeado")
        planned_end = col2.date_input("Fim planeado")
        submitted = st.form_submit_button("Criar Ticket", use_container_width=True)

    if not submitted:
        return
    if not reference.strip() or not title.strip():
        st.error("Referência e título são obrigatórios.")
        return
    if planned_end < planned_start:
        st.error("O fim planeado não pode anteceder o início.")
        return

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            INSERT INTO moc_tickets
                (tenant_id, ticket_reference, title, safety_impact_evaluated,
                 estimated_downtime_hours, planned_start, planned_end, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (tenant_id, reference.strip(), title.strip(), safety_evaluated,
             downtime, planned_start, planned_end, st.session_state.user_id),
        )
    audit.log_action(tenant_id, st.session_state.user_id, f"MOC_CREATED ref={reference.strip()}")
    st.success(f"Ticket {reference} criado em estado 'Draft'.")

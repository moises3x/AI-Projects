"""Incident Simulation & CNC Reporting (Domain 8)."""

import streamlit as st

from services.openrouter_client import generate_tabletop_scenario
from utils import audit
from utils.pii_masking import mask_pii


def render():
    st.title("Centro de Incidentes")

    tab_tabletop, tab_cnc = st.tabs(["Simulação Tabletop OT", "Notificação CNC"])
    with tab_tabletop:
        _render_tabletop()
    with tab_cnc:
        _render_cnc_form()


def _render_tabletop():
    if "tabletop_steps" not in st.session_state:
        st.session_state.tabletop_steps = []

    context = st.text_input(
        "Contexto do exercício",
        value="Operador offshore com rede SCADA segmentada e ligação satélite.",
    )

    for index, step in enumerate(st.session_state.tabletop_steps):
        st.markdown(f"**Passo {index + 1}**")
        st.markdown(step)
        st.divider()

    if not st.session_state.tabletop_steps:
        if st.button("Iniciar Exercício", use_container_width=True):
            _advance_tabletop(context, "")
    else:
        choice = st.text_input("A sua resposta (ex.: 'A' ou descrição da ação)")
        col1, col2 = st.columns(2)
        if col1.button("Submeter Resposta", use_container_width=True) and choice.strip():
            _advance_tabletop(context, choice)
        if col2.button("Terminar Exercício", use_container_width=True):
            audit.log_action(st.session_state.tenant_id, st.session_state.user_id,
                             f"TABLETOP_COMPLETED steps={len(st.session_state.tabletop_steps)}")
            st.session_state.tabletop_steps = []
            st.rerun()


def _advance_tabletop(context, choice):
    with st.spinner("A evoluir o cenário…"):
        try:
            step = generate_tabletop_scenario(context, st.session_state.tabletop_steps, choice)
        except Exception as exc:
            st.error(f"Simulação indisponível: {exc}")
            return
    st.session_state.tabletop_steps.append(step)
    st.rerun()


def _render_cnc_form():
    """CNC Emergency Form Generator: timeline, affected assets, containment
    steps, exported as the standard notification packet. PII in free text is
    masked before it enters the packet."""
    st.caption(
        "Gera o pacote de notificação no formato exigido pelo Centro Nacional "
        "de Cibersegurança."
    )
    company = st.text_input("Entidade notificante")
    timeline = st.text_area("Cronologia do ataque", height=140)
    affected = st.text_area("Ativos afetados", height=100)
    containment = st.text_area("Medidas de contenção implementadas", height=100)

    if st.button("Gerar Pacote CNC (PDF)", use_container_width=True):
        if not (timeline.strip() and affected.strip() and containment.strip()):
            st.warning("Preencha a cronologia, os ativos afetados e as medidas de contenção.")
            return
        from reports.pdf_export import generate_cnc_incident_packet

        pdf_bytes = generate_cnc_incident_packet(
            company or "Entidade Operadora",
            {
                "timeline": mask_pii(timeline),
                "affected_assets": mask_pii(affected),
                "containment_steps": mask_pii(containment),
            },
        )
        audit.log_action(st.session_state.tenant_id, st.session_state.user_id,
                         "CNC_INCIDENT_PACKET_GENERATED")
        st.download_button(
            "Descarregar Notificação CNC", data=pdf_bytes,
            file_name="notificacao_incidente_cnc.pdf", mime="application/pdf",
            use_container_width=True,
        )

"""Cross-Framework Compliance Engine (Domain 4, Milestone 3).

Maps IEC 62443 / ISO 27001 controls onto Angolan Decree 263/25, Lei 7/17 and
Lei 22/11, verifies evidence, and exports the Portuguese audit book PDF.
"""

import json
from pathlib import Path

import streamlit as st

from services.openrouter_client import verify_configuration_evidence
from utils import audit

FRAMEWORKS_PATH = Path(__file__).resolve().parent.parent / "data" / "frameworks.json"

LEI_22_11_QUESTIONS = [
    "Os dados pessoais de contratados são processados exclusivamente em centros de dados em Angola?",
    "Existe autorização da APD para transferências transfronteiriças de dados pessoais?",
    "Os contratos com subcontratantes incluem cláusulas de proteção de dados conformes à Lei 22/11?",
    "Os titulares dos dados foram informados das finalidades do tratamento?",
]


@st.cache_data
def load_frameworks() -> dict:
    with open(FRAMEWORKS_PATH, encoding="utf-8") as handle:
        return json.load(handle)


def render():
    st.title("Motor de Conformidade Multi-Quadro")

    tab_map, tab_lei, tab_evidence, tab_export = st.tabs([
        "Mapeamento de Controlos", "Auditoria Lei 22/11",
        "Verificação de Evidências", "Exportação para Inspeção",
    ])
    with tab_map:
        _render_mapping()
    with tab_lei:
        _render_lei_22_11()
    with tab_evidence:
        _render_evidence_verification()
    with tab_export:
        _render_export()


def _render_mapping():
    frameworks = load_frameworks()
    control_id = st.selectbox(
        "Controlo de referência", list(frameworks),
        format_func=lambda cid: f"{cid} — {frameworks[cid]['description']}",
    )
    control = frameworks[control_id]
    st.markdown(f"**Descrição:** {control['description']}")
    st.markdown("**Correspondências regulamentares:**")
    for mapped_id, mapped_desc in control["mappings"].items():
        st.markdown(f"- `{mapped_id}` — {mapped_desc}")


def _render_lei_22_11():
    """Interactive audit matrix for cross-border contractor data processing."""
    st.caption("Matriz de auditoria — Lei da Proteção de Dados (Lei n.º 22/11)")
    answers = {}
    for index, question in enumerate(LEI_22_11_QUESTIONS):
        answers[question] = st.radio(question, ["Sim", "Não", "Não sei"],
                                     horizontal=True, key=f"lei2211_{index}")
    if st.button("Avaliar Conformidade", use_container_width=True):
        failures = [q for q, a in answers.items() if a != "Sim"]
        if not failures:
            st.success("Sem alertas: as respostas indicam conformidade com a Lei 22/11.")
        else:
            st.error(
                "⚠️ Alerta para gestores de RH: os conjuntos de dados pessoais podem "
                "estar a sair de centros de dados angolanos sem salvaguardas adequadas."
            )
            for question in failures:
                st.markdown(f"- Rever: {question}")


def _render_evidence_verification():
    """Domain 12: Evidence-as-Code — configuration dumps parsed in isolation
    (text only, never executed) and evaluated by the AI verification layer."""
    frameworks = load_frameworks()
    control_id = st.selectbox("Controlo a verificar", list(frameworks), key="evidence_control")
    uploaded = st.file_uploader("Script de configuração (texto)", type=["txt", "cfg", "conf", "log"])
    pasted = st.text_area("… ou cole a configuração aqui")

    configuration_text = ""
    if uploaded is not None:
        configuration_text = uploaded.read().decode("utf-8", errors="replace")
    elif pasted.strip():
        configuration_text = pasted

    if st.button("Verificar Evidência", use_container_width=True):
        if not configuration_text.strip():
            st.warning("Forneça um script de configuração.")
            return
        with st.spinner("A analisar a configuração…"):
            try:
                result = verify_configuration_evidence(
                    control_id, frameworks[control_id]["description"], configuration_text
                )
            except Exception as exc:
                st.error(f"Verificação indisponível: {exc}")
                return
        status = result.get("status", "FAILED")
        (st.success if status == "PASSED" else st.error)(f"Estado: {status}")
        st.json(result)
        audit.log_action(st.session_state.tenant_id, st.session_state.user_id,
                         f"EVIDENCE_VERIFIED control={control_id} status={status}")


def _render_export():
    st.caption(
        "Gera o livro de auditoria completo em português profissional para "
        "inspetores estatais (Decreto 263/25 · Lei 7/17)."
    )
    company_name = st.text_input("Designação da entidade operadora", value="")
    if st.button("Gerar Livro de Auditoria (PDF)", use_container_width=True):
        from reports.pdf_export import generate_audit_book

        with st.spinner("A compilar o livro de auditoria…"):
            pdf_bytes = generate_audit_book(st.session_state.tenant_id,
                                            company_name or "Entidade Operadora")
        audit.log_action(st.session_state.tenant_id, st.session_state.user_id,
                         "AUDIT_BOOK_EXPORTED")
        st.download_button(
            "Descarregar PDF", data=pdf_bytes,
            file_name="livro_auditoria_conformidade.pdf", mime="application/pdf",
            use_container_width=True,
        )

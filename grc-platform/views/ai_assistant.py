"""Secure AI Processing Gateway (Domain 5, Milestone 4).

All outbound text passes the scrubbing proxy (IPs, oil-block identifiers,
asset tags) before reaching OpenRouter; bilingual output is presented
side-by-side in structured tabs.
"""

import json

import streamlit as st

from services.openrouter_client import (
    analyze_evidence_compliance,
    analyze_sbom_components,
    generate_bilingual_policy,
)
from utils import audit
from utils.sanitizer import sanitize_payload


def render():
    st.title("Assistente de IA — Governança e Documentação")
    st.caption(
        "Proxy de saída ativo: endereços IP, identificadores de blocos petrolíferos "
        "e etiquetas de ativos são removidos antes de qualquer chamada externa."
    )

    tab_policy, tab_evidence, tab_sbom, tab_preview = st.tabs([
        "Gerador de Políticas Bilingue", "Análise de Evidências",
        "Analisador SBOM", "Pré-visualizar Scrubbing",
    ])
    with tab_policy:
        _render_policy_generator()
    with tab_evidence:
        _render_evidence_analysis()
    with tab_sbom:
        _render_sbom_analyzer()
    with tab_preview:
        _render_scrub_preview()


def _render_policy_generator():
    topic = st.text_input("Tema da política (ex.: Gestão de Acessos Remotos a Sistemas OT)")
    context = st.text_area("Contexto da empresa (setor, dimensão, obrigações regulamentares)")
    if st.button("Gerar Política", use_container_width=True):
        if not topic.strip():
            st.warning("Indique o tema da política.")
            return
        with st.spinner("A gerar política bilingue…"):
            try:
                policy = generate_bilingual_policy(topic, context)
            except Exception as exc:
                st.error(f"Geração indisponível: {exc}")
                return
        col_pt, col_en = st.columns(2)
        with col_pt:
            st.subheader("Português")
            st.markdown(policy["portuguese_policy"])
        with col_en:
            st.subheader("English")
            st.markdown(policy["english_policy"])
        audit.log_action(st.session_state.tenant_id, st.session_state.user_id,
                         f"AI_POLICY_GENERATED topic={topic[:80]}")


def _render_evidence_analysis():
    requirement = st.text_input(
        "Requisito de conformidade",
        placeholder="Ex.: Todo o tráfego da zona OT para a rede corporativa deve ser negado por omissão",
    )
    evidence = st.text_area("Regras de firewall/router (dump de configuração)", height=220)
    if st.button("Analisar Evidência", use_container_width=True):
        if not requirement.strip() or not evidence.strip():
            st.warning("Forneça o requisito e a evidência.")
            return
        with st.spinner("A comparar regras com o requisito…"):
            try:
                result = analyze_evidence_compliance(requirement, evidence)
            except Exception as exc:
                st.error(f"Análise indisponível: {exc}")
                return
        status = result.get("status", "Non-Compliant")
        (st.success if status == "Compliant" else st.error)(f"Resultado: {status}")
        st.write(result.get("explanation", ""))


def _render_sbom_analyzer():
    st.caption("Carregue um inventário de componentes CycloneDX (JSON).")
    uploaded = st.file_uploader("Ficheiro SBOM", type=["json"])
    if uploaded is None:
        return
    try:
        sbom = json.loads(uploaded.read().decode("utf-8"))
        components = [
            {"name": c.get("name", "?"), "version": c.get("version", "?")}
            for c in sbom.get("components", [])
        ]
    except (json.JSONDecodeError, UnicodeDecodeError):
        st.error("Ficheiro SBOM inválido — esperado JSON CycloneDX.")
        return
    if not components:
        st.warning("O SBOM não contém componentes.")
        return
    st.write(f"{len(components)} componentes extraídos.")
    if st.button("Analisar Vulnerabilidades", use_container_width=True):
        with st.spinner("A analisar componentes…"):
            try:
                result = analyze_sbom_components(components)
            except Exception as exc:
                st.error(f"Análise indisponível: {exc}")
                return
        st.write(result.get("summary", ""))
        for finding in result.get("findings", []):
            cves = ", ".join(finding.get("known_cves", [])) or "—"
            st.markdown(
                f"- **{finding.get('component')} {finding.get('version')}** — "
                f"CVEs: {cves}. {finding.get('risk_note', '')}"
            )


def _render_scrub_preview():
    sample = st.text_area(
        "Texto a testar",
        value="O PLC 17-PLC-002 no Bloco 17 responde em 10.42.7.15 via Modbus.",
    )
    st.code(sanitize_payload(sample))
    st.caption("Isto é exatamente o que o endpoint externo receberia.")

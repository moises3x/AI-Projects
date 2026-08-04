"""Third-party portal — portal.makelaelite.com.

Separate application for the client's suppliers: entry is a single-use,
time-boxed link only. No accounts, no sessions shared with any other
surface, no sight of the operator's infrastructure — just the assigned
assessment survey.

    streamlit run portal_app/portal.py --server.port 8700
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from database.connection import system_transaction
from services.invites import hash_token, is_token_row_valid

st.set_page_config(page_title="Portal de Fornecedores — GRC Angola", page_icon="📋")

SURVEY_QUESTIONS = [
    "A empresa possui certificação ISO 27001 ou equivalente em vigor?",
    "Os acessos remotos a sistemas do cliente usam MFA e são registados?",
    "Existe processo formal de gestão de vulnerabilidades e correções?",
    "Os colaboradores com acesso a instalações receberam formação de cibersegurança?",
    "A empresa notifica incidentes de segurança ao cliente em menos de 24 horas?",
]


def resolve_link(token: str) -> dict | None:
    with system_transaction() as cur:
        cur.execute(
            """
            SELECT l.link_id, l.tenant_id, l.assessment_id, l.expires_at, l.used_at,
                   v.vendor_name, v.assessment_status
            FROM vendor_portal_links l
            JOIN vendor_assessments v ON v.assessment_id = l.assessment_id
            WHERE l.token_hash = %s
            """,
            (hash_token(token),),
        )
        link = cur.fetchone()
    if link is None or not is_token_row_valid(link):
        return None
    return link


def main():
    st.title("📋 Portal de Fornecedores")

    token = st.query_params.get("token", "")
    if not token:
        st.info(
            "Este portal só é acessível através da ligação temporária enviada "
            "pelo operador. Não existem contas de fornecedor."
        )
        return

    link = resolve_link(token)
    if link is None:
        st.error(
            "Ligação inválida, expirada ou já utilizada. Solicite uma nova "
            "ligação ao operador que o convidou."
        )
        return

    st.success(f"Inquérito de avaliação para **{link['vendor_name']}**")
    st.caption(f"Ligação de uso único, válida até {link['expires_at']:%d/%m/%Y %H:%M}.")

    with st.form("vendor_survey"):
        answers = {}
        for index, question in enumerate(SURVEY_QUESTIONS):
            answers[question] = st.radio(question, ["Sim", "Não", "Parcialmente"],
                                         horizontal=True, key=f"q_{index}")
        col1, col2 = st.columns(2)
        angolan_staff = col1.number_input("Engenheiros angolanos certificados no contrato",
                                          min_value=0, value=0)
        international_staff = col2.number_input("Pessoal internacional no contrato",
                                                min_value=0, value=0)
        remarks = st.text_area("Observações (opcional)")
        submitted = st.form_submit_button("Submeter Avaliação", use_container_width=True)

    if not submitted:
        return

    positive = sum(1 for a in answers.values() if a == "Sim")
    partial = sum(1 for a in answers.values() if a == "Parcialmente")
    score = round((positive + 0.5 * partial) / len(SURVEY_QUESTIONS) * 100.0, 2)
    total_staff = angolan_staff + international_staff
    local_pct = round(angolan_staff / total_staff * 100.0, 2) if total_staff else 0.0

    with system_transaction() as cur:
        # Single-use enforcement under lock: first submission wins.
        cur.execute(
            "SELECT used_at, expires_at FROM vendor_portal_links WHERE link_id = %s FOR UPDATE",
            (link["link_id"],),
        )
        current = cur.fetchone()
        if current is None or not is_token_row_valid(current):
            st.error("Esta ligação já foi utilizada.")
            return
        cur.execute(
            "UPDATE vendor_portal_links SET used_at = NOW() WHERE link_id = %s",
            (link["link_id"],),
        )
        cur.execute(
            """
            UPDATE vendor_assessments
            SET assessment_status = 'Submitted', compliance_score = %s,
                angolanizacao_percentage = %s
            WHERE assessment_id = %s
            """,
            (score, local_pct, link["assessment_id"]),
        )
        cur.execute(
            """
            INSERT INTO staff_notifications (tenant_id, severity, message)
            VALUES (%s, 'Info', %s)
            """,
            (link["tenant_id"],
             f"Inquérito submetido por {link['vendor_name']} — pontuação {score}. "
             f"Observações: {remarks.strip()[:500] or '—'}"),
        )

    st.success(
        "Avaliação submetida ao operador. A ligação foi consumida e deixa de "
        "estar acessível."
    )


main()

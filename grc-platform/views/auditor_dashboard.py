"""CNC Auditor read-only dashboard (Domains 1 & 13).

The Auditor Visibility Filter limits queries to pre-approved compliance
tables — no raw dumps, no asset editing, no billing access (enforced again
by the routing guard)."""

import pandas as pd
import streamlit as st

from database.connection import tenant_transaction

# Pre-approved export surface for CNC auditors.
APPROVED_EXPORTS = {
    "Registo de Riscos (resumo)": """
        SELECT title, likelihood, impact_operational, impact_safety,
               impact_environmental, status
        FROM risk_register WHERE tenant_id = %s ORDER BY status
    """,
    "Inventário de Ativos (classificação)": """
        SELECT asset_tag, purdue_level, location_block, industrial_protocol,
               criticality_score
        FROM asset_inventory WHERE tenant_id = %s ORDER BY purdue_level
    """,
    "Diário de Auditoria (ações)": """
        SELECT action_performed, timestamp
        FROM immutable_audit_log WHERE tenant_id = %s
        ORDER BY timestamp DESC LIMIT 500
    """,
}


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Painel do Auditor CNC")
    st.caption(
        "Acesso de leitura restrito a tabelas de conformidade pré-aprovadas. "
        "Operações de edição, eliminação e faturação estão bloqueadas para este perfil."
    )

    selection = st.selectbox("Conjunto de dados aprovado", list(APPROVED_EXPORTS))
    with tenant_transaction(tenant_id) as cur:
        cur.execute(APPROVED_EXPORTS[selection], (tenant_id,))
        rows = cur.fetchall()

    if not rows:
        st.info("Sem registos neste conjunto de dados.")
        return

    frame = pd.DataFrame(rows)
    st.dataframe(frame, use_container_width=True, hide_index=True)
    st.download_button(
        "Exportar CSV (conjunto aprovado)",
        data=frame.to_csv(index=False).encode("utf-8"),
        file_name="exportacao_auditor_cnc.csv",
        mime="text/csv",
        use_container_width=True,
    )

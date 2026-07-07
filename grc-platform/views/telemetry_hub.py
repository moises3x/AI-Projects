"""Active IT/OT Telemetry Ingestion Hub review queue (Domain 9)."""

import pandas as pd
import streamlit as st

from database.connection import tenant_transaction
from utils import audit


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Telemetria IT/OT")
    st.caption(
        "Alertas recebidos via webhook autenticado (/api/v1/telemetry/submit) "
        "de plataformas passivas: Claroty, Nozomi, Dragos, Defender for IoT."
    )

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT alert_id, source_vendor, external_asset_reference,
                   severity_level, is_processed, created_at
            FROM telemetry_alerts WHERE tenant_id = %s
            ORDER BY is_processed ASC, created_at DESC LIMIT 200
            """,
            (tenant_id,),
        )
        alerts = cur.fetchall()

    if not alerts:
        st.info("Nenhum alerta de telemetria recebido.")
        return

    st.dataframe(pd.DataFrame(alerts).drop(columns=["alert_id"]),
                 use_container_width=True, hide_index=True)

    unprocessed = [a for a in alerts if not a["is_processed"]]
    if not unprocessed:
        st.success("Fila de processamento vazia.")
        return

    alert = st.selectbox(
        "Alerta por processar", unprocessed,
        format_func=lambda a: f"[{a['severity_level']}] {a['source_vendor']} · {a['external_asset_reference']}",
    )
    if st.button("Marcar como Processado", use_container_width=True):
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                "UPDATE telemetry_alerts SET is_processed = TRUE WHERE alert_id = %s",
                (alert["alert_id"],),
            )
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"TELEMETRY_PROCESSED alert_id={alert['alert_id']}")
        st.rerun()

"""Executive dashboard: CSPI posture, drift indicator, and risk summary
(Domain 10)."""

import pandas as pd
import streamlit as st

from database.connection import tenant_transaction
from utils.scoring import calculate_cspi_score, detect_compliance_drift


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Painel Executivo")

    # Admin-departure safeguard: persistent warning while fewer than two
    # active administrators exist.
    from services.invites import admin_shortage_warning
    from views.user_management import count_active_admins

    shortage = admin_shortage_warning(count_active_admins(tenant_id))
    if shortage:
        st.warning(shortage)

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT
                COUNT(*) AS total,
                COUNT(*) FILTER (WHERE status IN ('Mitigated', 'Accepted_Board')) AS handled,
                COUNT(*) FILTER (
                    WHERE status NOT IN ('Mitigated', 'Accepted_Board')
                      AND likelihood * GREATEST(impact_operational, impact_safety, impact_environmental) >= 20
                ) AS critical_open,
                COALESCE(SUM(aoa_financial_exposure) FILTER (
                    WHERE status NOT IN ('Mitigated', 'Accepted_Board')), 0) AS open_exposure
            FROM risk_register WHERE tenant_id = %s
            """,
            (tenant_id,),
        )
        risk_stats = cur.fetchone()

        cur.execute(
            "SELECT COUNT(*) AS assets FROM asset_inventory WHERE tenant_id = %s",
            (tenant_id,),
        )
        asset_count = cur.fetchone()["assets"]

        cur.execute(
            """
            SELECT COUNT(*) AS unprocessed FROM telemetry_alerts
            WHERE tenant_id = %s AND is_processed = FALSE
            """,
            (tenant_id,),
        )
        unprocessed_alerts = cur.fetchone()["unprocessed"]

        cur.execute(
            """
            SELECT snapshot_date, cspi_score FROM compliance_snapshots
            WHERE tenant_id = %s ORDER BY snapshot_date DESC LIMIT 30
            """,
            (tenant_id,),
        )
        snapshots = cur.fetchall()

    cspi = calculate_cspi_score(risk_stats["total"], risk_stats["handled"],
                                risk_stats["critical_open"])
    trailing = [float(s["cspi_score"]) for s in reversed(snapshots)]
    drift = detect_compliance_drift(cspi, trailing)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Índice de Postura (CSPI)", f"{cspi:.2f}",
                delta=f"-{drift['drop_percent']}% vs. média 30d" if drift["drift_detected"] else None,
                delta_color="inverse")
    col2.metric("Ativos Registados", asset_count)
    col3.metric("Riscos Críticos Abertos", risk_stats["critical_open"])
    col4.metric("Alertas por Processar", unprocessed_alerts)

    if drift["drift_detected"]:
        st.error(
            f"⚠️ Desvio de conformidade anómalo: o CSPI atual ({cspi:.2f}) caiu "
            f"{drift['drop_percent']}% face à média móvel de 30 dias "
            f"({drift['rolling_average']})."
        )

    st.metric("Exposição Financeira Aberta", f"{float(risk_stats['open_exposure']):,.2f} Kz")

    if snapshots:
        st.subheader("Evolução do CSPI (30 dias)")
        frame = pd.DataFrame(reversed(snapshots)).set_index("snapshot_date")
        st.line_chart(frame["cspi_score"])

"""Tenant billing, licensing tiers, and multi-currency invoicing (Domain 11).
The router bars CNC_Auditor sessions from ever reaching this page."""

import streamlit as st

from database.connection import tenant_transaction
from services.licensing import TIER_DEFAULT_ALLOWANCES, build_invoice_summary, check_asset_allowance

TIER_MONTHLY_PRICE_USD = {
    "Standard": 1_500.00,
    "Professional": 4_800.00,
    "Enterprise_Deepwater": 12_500.00,
}


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Faturação e Licenciamento")

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT company_name, angolan_tax_id_nif, licensing_tier,
                   max_asset_allowance, subscription_status, currency_preference
            FROM tenants WHERE tenant_id = %s
            """,
            (tenant_id,),
        )
        tenant = cur.fetchone()

    col1, col2, col3 = st.columns(3)
    col1.metric("Escalão", tenant["licensing_tier"])
    col2.metric("Estado da Subscrição", tenant["subscription_status"])
    col3.metric("Moeda de Faturação", tenant["currency_preference"])

    allowance = check_asset_allowance(tenant_id)
    st.progress(
        min(allowance["current"] / max(allowance["allowance"], 1), 1.0),
        text=f"Utilização de ativos: {allowance['current']} / {allowance['allowance']}",
    )
    if not allowance["allowed"]:
        st.error("Capacidade de ativos esgotada — considere um escalão superior.")

    st.subheader("Escalões Disponíveis")
    for tier, asset_allowance in TIER_DEFAULT_ALLOWANCES.items():
        marker = " ✅ (atual)" if tier == tenant["licensing_tier"] else ""
        st.markdown(
            f"- **{tier}**{marker} — até {asset_allowance:,} ativos · "
            f"${TIER_MONTHLY_PRICE_USD[tier]:,.2f}/mês"
        )

    st.subheader("Resumo de Fatura (simulação)")
    from services.risk_engine import fetch_bna_usd_aoa_rate

    price_usd = TIER_MONTHLY_PRICE_USD[tenant["licensing_tier"]]
    currency = tenant["currency_preference"]
    amount = price_usd * fetch_bna_usd_aoa_rate() if currency == "AOA" else price_usd
    invoice = build_invoice_summary(
        tenant,
        [{"description": f"Subscrição mensal — {tenant['licensing_tier']}", "amount": amount}],
    )
    st.write(f"**{invoice['company_name']}** · NIF {invoice['nif']}")
    for item in invoice["line_items"]:
        st.write(f"- {item['description']}: {item['amount']:,.2f} {invoice['currency']}")
    st.metric("Total", invoice["formatted_total"])

"""Enterprise Tenant Billing, Licensing & SaaS Provisioning (Domain 11)."""

from database.connection import tenant_transaction

TIER_DEFAULT_ALLOWANCES = {
    "Standard": 250,
    "Professional": 1000,
    "Enterprise_Deepwater": 10000,
}


def check_asset_allowance(tenant_id) -> dict:
    """Asset Volume License Monitor: verify capacity before logging a new asset.

    Returns {'allowed': bool, 'current': int, 'allowance': int, 'tier': str}.
    """
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            "SELECT licensing_tier, max_asset_allowance FROM tenants WHERE tenant_id = %s",
            (tenant_id,),
        )
        tenant = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) AS asset_count FROM asset_inventory WHERE tenant_id = %s",
            (tenant_id,),
        )
        current = cur.fetchone()["asset_count"]

    allowance = tenant["max_asset_allowance"]
    return {
        "allowed": current < allowance,
        "current": current,
        "allowance": allowance,
        "tier": tenant["licensing_tier"],
    }


def build_invoice_summary(tenant: dict, line_items: list) -> dict:
    """Multi-Currency Billing Ledger: invoice totals in the tenant's
    preferred currency (AOA for local market, USD/EUR international)."""
    currency = tenant.get("currency_preference", "AOA")
    total = sum(item["amount"] for item in line_items)
    return {
        "company_name": tenant["company_name"],
        "nif": tenant["angolan_tax_id_nif"],
        "currency": currency,
        "line_items": line_items,
        "total": round(total, 2),
        "formatted_total": f"{total:,.2f} {currency}",
    }

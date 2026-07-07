"""Background scheduled tasks (Domains 3, 9, 10, 13).

Run daily from cron / systemd timers, e.g.:
    0 4 * * *  cd /opt/grc-platform && python -m services.scheduled_jobs
"""

import json
from datetime import date, timedelta

import requests

from database.connection import system_transaction, tenant_transaction

NVD_API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
TELEMETRY_RETENTION_DAYS = 730  # 2-year legal duration before cold-storage archive


def sync_nvd_vulnerabilities(days_back: int = 2) -> list:
    """Domain 9: fetch recent NVD CVE updates and flag catalog assets whose
    firmware version appears in a CPE match string. Returns raised risk rows."""
    start = (date.today() - timedelta(days=days_back)).isoformat() + "T00:00:00.000"
    end = date.today().isoformat() + "T23:59:59.999"
    response = requests.get(
        NVD_API_URL,
        params={"lastModStartDate": start, "lastModEndDate": end},
        timeout=60,
    )
    response.raise_for_status()
    cve_items = response.json().get("vulnerabilities", [])

    flagged = []
    with system_transaction() as cur:
        cur.execute("SELECT tenant_id FROM tenants WHERE subscription_status = 'Active'")
        tenant_ids = [row["tenant_id"] for row in cur.fetchall()]

    for tenant_id in tenant_ids:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                "SELECT asset_id, asset_name, firmware_version FROM asset_inventory WHERE tenant_id = %s",
                (tenant_id,),
            )
            assets = cur.fetchall()
            for item in cve_items:
                cve = item.get("cve", {})
                cve_id = cve.get("id", "")
                haystack = json.dumps(cve.get("configurations", []))
                for asset in assets:
                    version = asset["firmware_version"]
                    if version and version != "1.0.0" and f'"{version}"' in haystack:
                        cur.execute(
                            """
                            INSERT INTO risk_register
                                (tenant_id, title, description, linked_asset_id,
                                 likelihood, impact_operational, impact_safety,
                                 impact_environmental, status)
                            VALUES (%s, %s, %s, %s, 3, 3, 3, 2, 'Identified')
                            """,
                            (
                                tenant_id,
                                f"NVD: {cve_id} afeta {asset['asset_name']}",
                                f"Sincronização automática NVD: firmware {version} "
                                f"corresponde a configuração vulnerável em {cve_id}.",
                                asset["asset_id"],
                            ),
                        )
                        flagged.append({"tenant_id": str(tenant_id), "cve": cve_id,
                                        "asset": asset["asset_name"]})
    return flagged


def snapshot_daily_cspi():
    """Domain 10: persist each tenant's CSPI for drift tracking."""
    from utils.scoring import calculate_cspi_score

    with system_transaction() as cur:
        cur.execute("SELECT tenant_id FROM tenants WHERE subscription_status = 'Active'")
        tenant_ids = [row["tenant_id"] for row in cur.fetchall()]

    for tenant_id in tenant_ids:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE status IN ('Mitigated', 'Accepted_Board')) AS handled,
                    COUNT(*) FILTER (
                        WHERE status NOT IN ('Mitigated', 'Accepted_Board')
                          AND likelihood * GREATEST(impact_operational, impact_safety, impact_environmental) >= 20
                    ) AS critical_open
                FROM risk_register WHERE tenant_id = %s
                """,
                (tenant_id,),
            )
            counts = cur.fetchone()
            score = calculate_cspi_score(counts["total"], counts["handled"], counts["critical_open"])
            cur.execute(
                """
                INSERT INTO compliance_snapshots (tenant_id, cspi_score)
                VALUES (%s, %s)
                ON CONFLICT (tenant_id, snapshot_date) DO UPDATE SET cspi_score = EXCLUDED.cspi_score
                """,
                (tenant_id, score),
            )


def purge_expired_records():
    """Domain 13: archive/purge telemetry alerts beyond legal retention."""
    with system_transaction() as cur:
        cur.execute(
            "DELETE FROM telemetry_alerts WHERE is_processed = TRUE AND created_at < NOW() - INTERVAL '%s days'",
            (TELEMETRY_RETENTION_DAYS,),
        )


if __name__ == "__main__":
    snapshot_daily_cspi()
    purge_expired_records()
    try:
        sync_nvd_vulnerabilities()
    except requests.RequestException as exc:
        print(f"NVD sync skipped (network): {exc}")

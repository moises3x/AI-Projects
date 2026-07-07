"""Write-only immutable system ledger (Domains 1 & 8).

Each entry carries a SHA-256 hash chained to the tenant's previous entry,
so any tampering with historical rows breaks verification downstream. The
database trigger in schema.sql additionally rejects UPDATE/DELETE.
"""

import hashlib
from datetime import datetime, timezone

from database.connection import tenant_transaction

GENESIS_HASH = "0" * 64


def compute_entry_hash(previous_hash: str, tenant_id: str, user_id: str,
                       action: str, ip_address: str, timestamp_iso: str) -> str:
    material = f"{previous_hash}|{tenant_id}|{user_id}|{action}|{ip_address}|{timestamp_iso}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def log_action(tenant_id, user_id, action: str, ip_address: str = "0.0.0.0"):
    timestamp_iso = datetime.now(timezone.utc).isoformat()
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT cryptographic_hash FROM immutable_audit_log
            WHERE tenant_id = %s ORDER BY timestamp DESC LIMIT 1
            """,
            (tenant_id,),
        )
        row = cur.fetchone()
        previous_hash = row["cryptographic_hash"] if row else GENESIS_HASH
        entry_hash = compute_entry_hash(
            previous_hash, str(tenant_id), str(user_id), action, ip_address, timestamp_iso
        )
        cur.execute(
            """
            INSERT INTO immutable_audit_log
                (tenant_id, user_id, action_performed, ip_address, cryptographic_hash)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (tenant_id, user_id, action, ip_address, entry_hash),
        )
    return entry_hash

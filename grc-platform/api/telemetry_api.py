"""Passive Network Sensor Webhook Interface (Domain 9).

Token-authorized FastAPI sidecar that accepts alert payloads from passive
OT monitoring platforms (Claroty, Dragos, Nozomi, Defender for IoT) and
queues them in telemetry_alerts for processing.

Run alongside the Streamlit app:
    uvicorn api.telemetry_api:app --host 0.0.0.0 --port 8100
"""

import hmac
import json
import os

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from database.connection import tenant_transaction

app = FastAPI(title="GRC Telemetry Ingestion Hub", docs_url=None, redoc_url=None)
_bearer = HTTPBearer()

KNOWN_VENDORS = {"Claroty", "Nozomi", "Dragos", "Defender_IoT"}
SEVERITY_LEVELS = {"Low", "Medium", "High", "Critical"}


class TelemetrySubmission(BaseModel):
    tenant_id: str = Field(..., description="Tenant UUID the sensor is provisioned for")
    source_vendor: str
    external_asset_reference: str = Field(..., max_length=255)
    severity_level: str
    raw_payload: dict


def verify_token(credentials: HTTPAuthorizationCredentials = Security(_bearer)) -> str:
    expected = os.environ.get("TELEMETRY_API_TOKEN", "")
    if not expected or not hmac.compare_digest(credentials.credentials, expected):
        raise HTTPException(status_code=401, detail="Invalid ingestion token.")
    return credentials.credentials


@app.post("/api/v1/telemetry/submit", status_code=202)
def submit_telemetry(submission: TelemetrySubmission, _token: str = Depends(verify_token)):
    if submission.source_vendor not in KNOWN_VENDORS:
        raise HTTPException(status_code=422, detail=f"Unknown source vendor: {submission.source_vendor}")
    if submission.severity_level not in SEVERITY_LEVELS:
        raise HTTPException(status_code=422, detail=f"Invalid severity: {submission.severity_level}")

    with tenant_transaction(submission.tenant_id) as cur:
        cur.execute(
            """
            INSERT INTO telemetry_alerts
                (tenant_id, source_vendor, external_asset_reference, severity_level, raw_payload_json)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING alert_id
            """,
            (
                submission.tenant_id,
                submission.source_vendor,
                submission.external_asset_reference,
                submission.severity_level,
                json.dumps(submission.raw_payload, ensure_ascii=False),
            ),
        )
        alert_id = cur.fetchone()["alert_id"]

    return {"status": "queued", "alert_id": str(alert_id)}

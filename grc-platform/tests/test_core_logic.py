"""Unit tests for the pure-logic layers (no database or network required)."""

import pytest

from services.protocol_profiler import profile_protocol
from services.risk_engine import (
    calculate_financial_exposure,
    downtime_loss_index,
    estimate_regulatory_penalty,
    requires_four_eyes_approval,
)
from utils.geo import haversine_distance_meters, verify_onsite_audit
from utils.pii_masking import mask_pii
from utils.sanitizer import sanitize_payload
from utils.scoring import calculate_cspi_score, detect_compliance_drift


# --- Domain 5: outbound scrubbing pipeline --------------------------------

def test_sanitizer_strips_ipv4():
    assert "10.42.7.15" not in sanitize_payload("PLC responde em 10.42.7.15")
    assert "[PROXIED_IP_ADDRESS]" in sanitize_payload("gateway 192.168.1.1 ativo")


def test_sanitizer_strips_offshore_blocks():
    result = sanitize_payload("Falha no Bloco 17 e no Block 32")
    assert "Bloco 17" not in result and "Block 32" not in result
    assert result.count("[PROXIED_OFFSHORE_BLOCK]") == 2


def test_sanitizer_strips_asset_tags():
    result = sanitize_payload("Tag: 17-PLC-002 e 32-HMI-0041")
    assert "17-PLC-002" not in result and "32-HMI-0041" not in result


def test_sanitizer_leaves_clean_text_untouched():
    text = "Relatório trimestral de conformidade sem dados sensíveis."
    assert sanitize_payload(text) == text


# --- Domain 13: PII masking ------------------------------------------------

def test_mask_pii_bilhete_identidade():
    assert "004523187LA042" not in mask_pii("BI do contratado: 004523187LA042")


def test_mask_pii_angolan_phone():
    masked = mask_pii("Contactar +244 923 456 789 ou 923456789")
    assert "923 456 789" not in masked and "923456789" not in masked


# --- Domain 10: CSPI & drift -----------------------------------------------

def test_cspi_zero_controls_returns_zero():
    assert calculate_cspi_score(0, 0, 0) == 0.0


def test_cspi_weighted_penalty():
    # 80/100 passed = 80.0 base, 4 critical risks * 4.5 = 18.0 penalty
    assert calculate_cspi_score(100, 80, 4) == 62.0


def test_cspi_floor_at_zero():
    assert calculate_cspi_score(10, 1, 10) == 0.0


def test_drift_detected_beyond_five_percent():
    drift = detect_compliance_drift(80.0, [90.0] * 30)
    assert drift["drift_detected"] is True
    assert drift["drop_percent"] == pytest.approx(11.11, abs=0.01)


def test_drift_not_detected_within_threshold():
    assert detect_compliance_drift(87.0, [90.0] * 30)["drift_detected"] is False


def test_drift_empty_history():
    assert detect_compliance_drift(50.0, [])["drift_detected"] is False


# --- Domain 2: geospatial onsite verification -------------------------------

def test_haversine_known_distance():
    # Luanda -> Soyo great-circle distance is roughly 315 km
    distance = haversine_distance_meters(-8.8383, 13.2344, -6.1349, 12.3689)
    assert 300_000 < distance < 330_000


def test_onsite_audit_within_threshold():
    check = verify_onsite_audit(-8.8383, 13.2344, -8.8383, 13.2344)
    assert check["verified_onsite"] is True and check["flag"] is None


def test_onsite_audit_beyond_threshold_flagged():
    # ~1.1 km north of the asset
    check = verify_onsite_audit(-8.8383, 13.2344, -8.8283, 13.2344)
    assert check["verified_onsite"] is False
    assert check["flag"] == "Auditoria Remota Não Verificada"


# --- Domain 3: risk quantification ------------------------------------------

def test_financial_exposure_matches_db_trigger_formula():
    # likelihood 4, impacts (5,4,3) -> avg 4.0 -> 4 * 4 * 850000 = 13,600,000
    assert calculate_financial_exposure(4, 5, 4, 3) == 13_600_000.00


def test_downtime_loss_index_explicit_rates():
    result = downtime_loss_index(150_000, 12, brent_usd=80.0, bna_rate=900.0)
    assert result["lost_barrels"] == 75_000.0
    assert result["loss_usd"] == 6_000_000.00
    assert result["loss_aoa"] == 5_400_000_000.00


def test_regulatory_penalty_only_when_pii_exposed():
    assert estimate_regulatory_penalty(False) is None
    penalty = estimate_regulatory_penalty(True)
    assert "Lei n.º 22/11" in penalty["framework"]


# --- Domain 1: four-eyes gate -------------------------------------------------

@pytest.mark.parametrize("level,expected", [
    (0, True), (1, True), (2, True), (3, False), (4, False), (5, False), (None, False),
])
def test_four_eyes_applies_to_purdue_0_to_2(level, expected):
    assert requires_four_eyes_approval(level) is expected


# --- Domain 2: protocol threat profiler ---------------------------------------

def test_modbus_and_dnp3_get_cleartext_alert():
    for protocol in ("Modbus", "DNP3"):
        note = profile_protocol(protocol)
        assert "texto limpo" in note and "injeção de comandos" in note


def test_opcua_gets_crypto_verification_note():
    assert "criptográfica" in profile_protocol("OPC-UA")


def test_unknown_protocol_gets_no_note():
    assert profile_protocol("None") == ""

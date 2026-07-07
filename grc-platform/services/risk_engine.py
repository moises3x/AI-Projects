"""Advanced Risk Assessment & Financial Quantification (Domain 3)."""

import os

import requests

BASE_MULTIPLIER_AOA = 850_000.00


def calculate_financial_exposure(likelihood: int, impact_operational: int,
                                 impact_safety: int, impact_environmental: int) -> float:
    """Mirror of the database trigger `calculate_financial_exposure`, used for
    live preview in forms before the row is committed."""
    avg_impact = (impact_operational + impact_safety + impact_environmental) / 3.0
    return round(likelihood * avg_impact * BASE_MULTIPLIER_AOA, 2)


# --- Production Downtime Loss Index Engine -------------------------------
# A daily cron task (see services/scheduled_jobs.py) refreshes these feeds;
# offline platforms fall back to the last known reference values below.

FALLBACK_BRENT_USD = 82.50
FALLBACK_BNA_USD_AOA_RATE = 920.00


def fetch_brent_price_usd() -> float:
    url = os.environ.get("BRENT_PRICE_API_URL", "")
    if url:
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            return float(response.json()["price"])
        except Exception:
            pass
    return FALLBACK_BRENT_USD


def fetch_bna_usd_aoa_rate() -> float:
    url = os.environ.get("BNA_RATE_API_URL", "")
    if url:
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            return float(response.json()["rate"])
        except Exception:
            pass
    return FALLBACK_BNA_USD_AOA_RATE


def downtime_loss_index(daily_barrel_capacity: float, downtime_hours: float,
                        brent_usd: float = None, bna_rate: float = None) -> dict:
    """Real-time financial impact of production downtime, in USD and AOA."""
    brent_usd = brent_usd if brent_usd is not None else fetch_brent_price_usd()
    bna_rate = bna_rate if bna_rate is not None else fetch_bna_usd_aoa_rate()
    lost_barrels = daily_barrel_capacity * (downtime_hours / 24.0)
    loss_usd = lost_barrels * brent_usd
    return {
        "lost_barrels": round(lost_barrels, 1),
        "loss_usd": round(loss_usd, 2),
        "loss_aoa": round(loss_usd * bna_rate, 2),
        "brent_usd": brent_usd,
        "bna_rate": bna_rate,
    }


# --- Regulatory Penalty Estimator Matrix (APD / Lei 22/11) ----------------
APD_PENALTY_MATRIX = {
    "pii_exposure": {
        "framework": "Lei n.º 22/11 — Proteção de Dados Pessoais (APD)",
        "flag": "Exposição de dados pessoais detectada — sujeito ao regime "
                "sancionatório da Agência de Proteção de Dados.",
        "fine_range_aoa": (7_500_000.00, 150_000_000.00),
    },
}


def estimate_regulatory_penalty(exposes_personal_data: bool) -> dict | None:
    if not exposes_personal_data:
        return None
    return APD_PENALTY_MATRIX["pii_exposure"]


def requires_four_eyes_approval(purdue_level: int | None) -> bool:
    """Dual-Signoff Gate (Domain 1): remediations or exceptions on SCADA
    devices at Purdue Levels 0-2 stay locked in Under_MOC_Review until a
    CISO countersigns."""
    return purdue_level is not None and 0 <= purdue_level <= 2

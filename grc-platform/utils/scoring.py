"""Continuous Compliance Scoring & Analytics (Domain 10)."""


def calculate_cspi_score(total_controls: int, passed_controls: int,
                         critical_unmitigated_risks: int) -> float:
    if total_controls == 0:
        return 0.0
    base_compliance = (passed_controls / total_controls) * 100.0
    risk_penalty = critical_unmitigated_risks * 4.5
    final_score = max(base_compliance - risk_penalty, 0.0)
    return round(final_score, 2)


DRIFT_THRESHOLD_PERCENT = 5.0


def detect_compliance_drift(current_score: float, trailing_scores: list) -> dict:
    """Flag anomalous drift when the current CSPI drops more than 5%
    below the rolling 30-day average."""
    window = [s for s in trailing_scores[-30:] if s is not None]
    if not window:
        return {"drift_detected": False, "rolling_average": None, "drop_percent": 0.0}
    rolling_average = sum(window) / len(window)
    if rolling_average <= 0:
        return {"drift_detected": False, "rolling_average": rolling_average, "drop_percent": 0.0}
    drop_percent = ((rolling_average - current_score) / rolling_average) * 100.0
    return {
        "drift_detected": drop_percent > DRIFT_THRESHOLD_PERCENT,
        "rolling_average": round(rolling_average, 2),
        "drop_percent": round(drop_percent, 2),
    }

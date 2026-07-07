"""Geospatial Onsite Verification (Domain 2).

An asset audit submitted from a device whose reported coordinates lie more
than 250 m from the asset record is flagged 'Auditoria Remota Não
Verificada' in the system log.
"""

import math

ONSITE_THRESHOLD_METERS = 250.0
_EARTH_RADIUS_METERS = 6_371_000.0


def haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * _EARTH_RADIUS_METERS * math.asin(math.sqrt(a))


def verify_onsite_audit(asset_lat: float, asset_lon: float,
                        device_lat: float, device_lon: float) -> dict:
    distance = haversine_distance_meters(asset_lat, asset_lon, device_lat, device_lon)
    verified = distance <= ONSITE_THRESHOLD_METERS
    return {
        "verified_onsite": verified,
        "distance_meters": round(distance, 1),
        "flag": None if verified else "Auditoria Remota Não Verificada",
    }

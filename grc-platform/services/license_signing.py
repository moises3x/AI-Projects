"""Signed license issuance and verification (Ed25519).

The control plane holds the private key and signs the organization's
license profile at provisioning; the client application verifies with the
public key, so a tampered database row cannot fabricate entitlements.
"""

import base64
import json
from datetime import date

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


def generate_keypair() -> tuple[str, str]:
    """Return (private_key_b64, public_key_b64) for environment configuration."""
    private_key = Ed25519PrivateKey.generate()
    private_b64 = base64.b64encode(
        private_key.private_bytes(
            serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,
            serialization.NoEncryption(),
        )
    ).decode("ascii")
    public_b64 = base64.b64encode(
        private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
    ).decode("ascii")
    return private_b64, public_b64


def canonical_license_payload(license_data: dict) -> bytes:
    """Deterministic serialization so signatures survive storage round-trips."""
    normalized = {
        key: (value.isoformat() if isinstance(value, date) else value)
        for key, value in license_data.items()
    }
    return json.dumps(normalized, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def sign_license(license_data: dict, private_key_b64: str) -> str:
    key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_key_b64))
    signature = key.sign(canonical_license_payload(license_data))
    return base64.b64encode(signature).decode("ascii")


def verify_license(license_data: dict, signature_b64: str, public_key_b64: str) -> bool:
    try:
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64))
        key.verify(base64.b64decode(signature_b64), canonical_license_payload(license_data))
        return True
    except Exception:
        return False

"""Unit tests for the account-architecture logic (no database required)."""

from datetime import datetime, timedelta, timezone

import pyotp
import pytest

from services import mfa
from services.invites import (
    EMERGENCY_REVALIDATION_DAYS,
    INVITE_VALIDITY_HOURS,
    admin_shortage_warning,
    emergency_revalidation_due,
    generate_emergency_password,
    generate_token,
    hash_token,
    invite_expiry,
    is_token_row_valid,
)
from services.license_signing import generate_keypair, sign_license, verify_license


# --- Single-use tokens -------------------------------------------------------

def test_token_hash_roundtrip():
    token, token_hash = generate_token()
    assert hash_token(token) == token_hash
    assert token not in token_hash  # cleartext never derivable from storage


def test_tokens_are_unique():
    assert generate_token()[0] != generate_token()[0]


def test_invite_expiry_is_72_hours():
    now = datetime(2026, 8, 4, 12, 0, tzinfo=timezone.utc)
    assert invite_expiry(now) - now == timedelta(hours=INVITE_VALIDITY_HOURS)


def test_token_row_validity():
    now = datetime.now(timezone.utc)
    assert is_token_row_valid({"used_at": None, "expires_at": now + timedelta(hours=1)}, now)
    assert not is_token_row_valid({"used_at": now, "expires_at": now + timedelta(hours=1)}, now)
    assert not is_token_row_valid({"used_at": None, "expires_at": now - timedelta(minutes=1)}, now)


# --- Emergency accounts ------------------------------------------------------

def test_emergency_revalidation_semiannual():
    now = datetime.now(timezone.utc)
    assert emergency_revalidation_due(None, now) is True
    assert emergency_revalidation_due(now - timedelta(days=30), now) is False
    assert emergency_revalidation_due(
        now - timedelta(days=EMERGENCY_REVALIDATION_DAYS + 1), now) is True


def test_emergency_password_strength():
    password = generate_emergency_password()
    assert len(password) >= 24
    assert password != generate_emergency_password()


# --- Two-admin rule ----------------------------------------------------------

def test_admin_shortage_warnings():
    assert admin_shortage_warning(2) is None
    assert admin_shortage_warning(5) is None
    assert "um administrador" in admin_shortage_warning(1)
    assert "Nenhum administrador" in admin_shortage_warning(0)


# --- Signed licenses ---------------------------------------------------------

def test_license_sign_and_verify():
    private_b64, public_b64 = generate_keypair()
    license_data = {"nif": "5417000000", "modules": ["core", "risk"],
                    "valid_until": "2027-08-04", "max_users": 25}
    signature = sign_license(license_data, private_b64)
    assert verify_license(license_data, signature, public_b64) is True


def test_license_tamper_detected():
    private_b64, public_b64 = generate_keypair()
    license_data = {"nif": "5417000000", "max_users": 25}
    signature = sign_license(license_data, private_b64)
    tampered = dict(license_data, max_users=9999)
    assert verify_license(tampered, signature, public_b64) is False


def test_license_wrong_key_rejected():
    private_b64, _ = generate_keypair()
    _, other_public = generate_keypair()
    license_data = {"nif": "5417000000"}
    signature = sign_license(license_data, private_b64)
    assert verify_license(license_data, signature, other_public) is False


# --- TOTP MFA ----------------------------------------------------------------

def test_totp_accepts_current_code():
    secret = mfa.generate_secret()
    code = pyotp.TOTP(secret).now()
    assert mfa.verify_code(secret, code) is True
    assert mfa.verify_code(secret, f" {code[:3]} {code[3:]} ") is True  # tolerant input


def test_totp_rejects_wrong_code():
    secret = mfa.generate_secret()
    wrong = str((int(pyotp.TOTP(secret).now()) + 1) % 1_000_000).zfill(6)
    assert mfa.verify_code(secret, wrong) is False
    assert mfa.verify_code(secret, "") is False
    assert mfa.verify_code("", "123456") is False


def test_provisioning_uri_contains_issuer_and_account():
    secret = mfa.generate_secret()
    uri = mfa.provisioning_uri(secret, "admin@operadora.ao")
    assert uri.startswith("otpauth://totp/")
    assert "admin%40operadora.ao" in uri

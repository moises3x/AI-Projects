"""TOTP multi-factor authentication.

The client application enforces TOTP for every human account before any
other action on first session. Emergency (break-glass) accounts are exempt
by design — they must work while the IdP or a phone fleet is down — which
is why their use triggers immediate alerts instead.

The control plane baseline is also TOTP at application level; physical-key
(FIDO2/WebAuthn) enforcement belongs on the reverse proxy / IdP fronting
admin.makelaelite.com, as documented in the README.
"""

import pyotp

ISSUER = "GRC Angola"


def generate_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str, account_email: str) -> str:
    """otpauth:// URI for authenticator apps (shown alongside the secret)."""
    return pyotp.TOTP(secret).provisioning_uri(name=account_email, issuer_name=ISSUER)


def verify_code(secret: str, code: str) -> bool:
    if not secret or not code:
        return False
    return pyotp.TOTP(secret).verify(code.strip().replace(" ", ""), valid_window=1)

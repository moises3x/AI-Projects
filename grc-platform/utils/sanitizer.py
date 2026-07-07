"""Outbound Data Scrubbing Proxy Engine (Domain 5).

Multi-stage regex pipeline that strips operationally sensitive patterns
from any text before it leaves the platform toward external AI endpoints.
"""

import re

_IPV4_PATTERN = re.compile(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b")
_BLOCK_PATTERN = re.compile(r"\b(Bloco|Block)\s?\d+\b", re.IGNORECASE)
_ASSET_TAG_PATTERN = re.compile(r"\b\d{2}-[A-Z0-9]{2,4}-\d{3,4}\b")


def sanitize_payload(text: str) -> str:
    # Remove standard IPv4 Addresses
    text = _IPV4_PATTERN.sub("[PROXIED_IP_ADDRESS]", text)
    # Remove references to oil block structures
    text = _BLOCK_PATTERN.sub("[PROXIED_OFFSHORE_BLOCK]", text)
    # Remove tags like Tag: 17-PLC-002
    text = _ASSET_TAG_PATTERN.sub("[PROXIED_ASSET_TAG]", text)
    return text

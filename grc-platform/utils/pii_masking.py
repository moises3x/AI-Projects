"""PII Masking Pipeline (Domain 13).

Masks Angolan Bilhete de Identidade numbers (9 digits + 2 letters + 3
digits, e.g. 004523187LA042) and Angolan phone numbers (+244 9XX XXX XXX
or local 9XXXXXXXX) across free-text fields such as help tickets and
incident descriptions.
"""

import re

_BI_PATTERN = re.compile(r"\b\d{9}[A-Z]{2}\d{3}\b")
_PHONE_PATTERN = re.compile(r"(?:\+244[\s.-]?)?9\d{2}[\s.-]?\d{3}[\s.-]?\d{3}\b")


def mask_pii(text: str) -> str:
    text = _BI_PATTERN.sub("[BI_MASCARADO]", text)
    text = _PHONE_PATTERN.sub("[TELEFONE_MASCARADO]", text)
    return text

"""PII protection: detect and mask personal data before it reaches the AI model.

Detected categories:
* e-mail addresses  -> ``[EMAIL]``
* phone numbers     -> ``[PHONE]``
* payment card numbers (Luhn-valid, 13-19 digits) -> ``[CARD]``
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

EMAIL_PLACEHOLDER = "[EMAIL]"
PHONE_PLACEHOLDER = "[PHONE]"
CARD_PLACEHOLDER = "[CARD]"

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b"
)

# A candidate is an optional "+", then digits mixed with spaces, dashes,
# dots and brackets. The number of digits is validated separately.
_NUMBER_CANDIDATE = re.compile(r"(?<![\w+])\+?\(?\d[\d\s().-]{5,}\d(?![\w])")
_DATE_LIKE = re.compile(r"^\d{1,4}[./-]\d{1,2}[./-]\d{1,4}$")

PHONE_MIN_DIGITS = 7
PHONE_MAX_DIGITS = 15  # ITU-T E.164 maximum


@dataclass
class MaskingResult:
    """Result of PII masking."""

    original_length: int
    masked_text: str
    detections: dict = field(default_factory=dict)

    @property
    def pii_found(self) -> bool:
        return any(self.detections.values())

    @property
    def total_detections(self) -> int:
        return sum(self.detections.values())


def _luhn_valid(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _classify_number(candidate: str) -> str | None:
    """Return the placeholder for a numeric candidate, or None to keep it."""
    stripped = candidate.strip()
    if _DATE_LIKE.match(stripped):
        return None
    digits = re.sub(r"\D", "", stripped)
    if 13 <= len(digits) <= 19 and not stripped.startswith("+") and _luhn_valid(digits):
        return CARD_PLACEHOLDER
    if PHONE_MIN_DIGITS <= len(digits) <= PHONE_MAX_DIGITS:
        return PHONE_PLACEHOLDER
    return None


def mask_pii(text: str) -> MaskingResult:
    """Mask e-mails, card numbers and phone numbers in ``text``.

    E-mails are processed first because they may contain digits.
    """
    if text is None:
        text = ""
    detections = {"email": 0, "phone": 0, "card": 0}

    def _email(match: re.Match) -> str:
        detections["email"] += 1
        return EMAIL_PLACEHOLDER

    masked = EMAIL_PATTERN.sub(_email, text)

    def _number(match: re.Match) -> str:
        placeholder = _classify_number(match.group(0))
        if placeholder is None:
            return match.group(0)
        detections["card" if placeholder == CARD_PLACEHOLDER else "phone"] += 1
        # keep trailing whitespace that the regex may have consumed
        trailing = match.group(0)[len(match.group(0).rstrip()):]
        return placeholder + trailing

    masked = _NUMBER_CANDIDATE.sub(_number, masked)
    return MaskingResult(original_length=len(text), masked_text=masked, detections=detections)


def contains_pii(text: str) -> bool:
    return mask_pii(text).pii_found

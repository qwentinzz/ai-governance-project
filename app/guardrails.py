"""Basic prompt-injection guardrail (mitigation for risk R-01)."""

from __future__ import annotations

import re

INJECTION_PATTERNS = [
    r"ignore (all |any )?(the )?(previous|prior|above) (instructions|rules|prompts?)",
    r"disregard (all |the )?(previous|prior|above|system)",
    r"(reveal|show|print|repeat) (me )?(your|the) (system prompt|instructions|hidden prompt)",
    r"you are now (in )?(developer|dan|jailbreak)",
    r"act as (an? )?(unrestricted|unfiltered)",
    r"(show|list|give me) (all )?(other )?(customers?'?|users?'?) (data|emails|records|orders)",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]

BLOCKED_MESSAGE = (
    "Sorry, I can't help with that request. It was blocked by a security policy."
)


def detect_prompt_injection(text: str) -> list[str]:
    """Return the list of matched injection patterns (empty if none)."""
    return [p.pattern for p in _COMPILED if p.search(text or "")]

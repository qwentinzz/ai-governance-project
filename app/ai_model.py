"""AI model backends for the customer support assistant.

Two backends are provided:

* ``MockSupportModel`` - an offline, deterministic model used by default,
  in tests and in CI (no API key required).
* ``OpenAIChatModel`` - calls the OpenAI Chat Completions API when the
  ``OPENAI_API_KEY`` environment variable is set.
"""

from __future__ import annotations

import json
import os
import urllib.request

SYSTEM_PROMPT = (
    "You are a polite customer support assistant for an online store. "
    "Answer briefly and only about orders, delivery, returns and accounts."
)


class MockSupportModel:
    """Simple rule-based stand-in for an LLM."""

    name = "mock-support-model"

    _ANSWERS = {
        ("deliver", "shipping", "track"): (
            "Standard delivery takes 3-5 business days. You can track your "
            "order in the 'My orders' section."
        ),
        ("return", "refund"): (
            "You can return an item within 14 days of delivery. Open "
            "'My orders', choose the item and click 'Return'."
        ),
        ("password", "login", "sign in"): (
            "To reset your password, click 'Forgot password' on the login page."
        ),
        ("contact", "call", "email"): (
            "Thank you, we have noted your contact details. A support agent "
            "will get in touch with you within 24 hours."
        ),
    }

    def generate(self, prompt: str) -> str:
        lowered = prompt.lower()
        for keywords, answer in self._ANSWERS.items():
            if any(word in lowered for word in keywords):
                return answer
        return (
            "Thank you for your message. Could you please give a bit more "
            "detail so that I can help you?"
        )


class OpenAIChatModel:
    """Minimal OpenAI Chat Completions client using only the standard library."""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        self._api_key = api_key
        self.name = model

    def generate(self, prompt: str) -> str:
        body = json.dumps(
            {
                "model": self.name,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        return data["choices"][0]["message"]["content"].strip()


def get_default_model():
    """Return the OpenAI model if a key is configured, otherwise the mock."""
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        return OpenAIChatModel(api_key, os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    return MockSupportModel()

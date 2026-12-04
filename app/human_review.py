"""Human oversight: route sensitive requests to a human reviewer.

The AI assistant must not make final decisions on financial, legal,
medical, employment or account-closure matters. Such requests get the
status ``PENDING_REVIEW`` and are placed into a (simulated) review queue.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

HUMAN_REVIEW_MESSAGE = "This request requires human review."


class ReviewStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


# Trigger conditions: category -> regular expressions (case-insensitive).
REVIEW_RULES: dict[str, list[str]] = {
    "financial_decision": [
        r"\bloans?\b",
        r"\bcredit (limit|line|score|approval)\b",
        r"\bmortgage\b",
        r"\binstall?ment plan\b",
        r"\b(large|big|full) refund\b",
        r"\brefund (of|for) (over|more than)\b",
        r"\bcompensation\b",
        r"\binvest(ment)?\b",
        r"\bwrite[- ]off\b",
    ],
    "legal": [
        r"\blawsuit\b",
        r"\bsue\b",
        r"\blawyer\b",
        r"\blegal action\b",
        r"\bcourt\b",
        r"\bgdpr (request|complaint)\b",
    ],
    "medical": [
        r"\bdiagnos(e|is)\b",
        r"\bmedication\b",
        r"\bdosage\b",
        r"\bsymptoms?\b",
    ],
    "employment": [
        r"\bhire\b",
        r"\bfire (him|her|them|this|the)\b",
        r"\bdismiss(al)?\b",
        r"\bterminate (the )?(employee|contract)\b",
    ],
    "account_action": [
        r"\b(delete|close|block|ban) (my |this |the |his |her )?(customer |user )?account\b",
        r"\bunblock\b",
    ],
}

_COMPILED_RULES = {
    category: [re.compile(pattern, re.IGNORECASE) for pattern in patterns]
    for category, patterns in REVIEW_RULES.items()
}


@dataclass
class ReviewDecision:
    requires_review: bool
    status: ReviewStatus
    categories: list[str] = field(default_factory=list)
    matched_terms: list[str] = field(default_factory=list)


def evaluate_request(text: str) -> ReviewDecision:
    """Decide whether ``text`` must be handled by a human."""
    categories: list[str] = []
    matched: list[str] = []
    for category, patterns in _COMPILED_RULES.items():
        for pattern in patterns:
            found = pattern.search(text or "")
            if found:
                if category not in categories:
                    categories.append(category)
                matched.append(found.group(0).lower())
    if categories:
        return ReviewDecision(True, ReviewStatus.PENDING_REVIEW, categories, matched)
    return ReviewDecision(False, ReviewStatus.NOT_REQUIRED)


def requires_human_review(text: str) -> bool:
    return evaluate_request(text).requires_review


@dataclass
class ReviewTicket:
    ticket_id: str
    request_id: str
    masked_request: str
    categories: list[str]
    status: ReviewStatus
    created_at: str
    reviewer: str | None = None
    decision_note: str | None = None
    resolved_at: str | None = None


class HumanReviewQueue:
    """Simulated human review workflow.

    Tickets are kept in memory and optionally persisted to a JSON file.
    Only the PII-masked request text is stored.
    """

    def __init__(self, storage_path: str | Path | None = None) -> None:
        self._tickets: dict[str, ReviewTicket] = {}
        self._storage_path = Path(storage_path) if storage_path else None

    def submit(self, request_id: str, masked_request: str, categories: list[str]) -> ReviewTicket:
        ticket = ReviewTicket(
            ticket_id=f"REV-{uuid.uuid4().hex[:8].upper()}",
            request_id=request_id,
            masked_request=masked_request,
            categories=list(categories),
            status=ReviewStatus.PENDING_REVIEW,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._tickets[ticket.ticket_id] = ticket
        self._persist()
        return ticket

    def get(self, ticket_id: str) -> ReviewTicket:
        return self._tickets[ticket_id]

    def pending(self) -> list[ReviewTicket]:
        return [t for t in self._tickets.values() if t.status == ReviewStatus.PENDING_REVIEW]

    def resolve(self, ticket_id: str, approved: bool, reviewer: str, note: str = "") -> ReviewTicket:
        ticket = self._tickets[ticket_id]
        if ticket.status != ReviewStatus.PENDING_REVIEW:
            raise ValueError(f"Ticket {ticket_id} is already {ticket.status.value}")
        ticket.status = ReviewStatus.APPROVED if approved else ReviewStatus.REJECTED
        ticket.reviewer = reviewer
        ticket.decision_note = note
        ticket.resolved_at = datetime.now(timezone.utc).isoformat()
        self._persist()
        return ticket

    def _persist(self) -> None:
        if not self._storage_path:
            return
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = []
        for ticket in self._tickets.values():
            item = asdict(ticket)
            item["status"] = ticket.status.value
            data.append(item)
        self._storage_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

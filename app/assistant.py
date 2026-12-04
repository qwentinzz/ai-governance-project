"""Customer support assistant with AI governance controls.

Request pipeline:

1. USER_REQUEST_RECEIVED is logged (length and channel only, no raw text).
2. Prompt-injection guardrail - blocks known attack patterns.
3. PII masking - e-mails, phone numbers and card numbers are replaced with
   placeholders. Only the masked text is used from here on.
4. Human oversight - sensitive decisions get status PENDING_REVIEW and the
   AI model is NOT called.
5. AI model call with the masked text; the response is labelled as
   AI-generated (transparency) and AI_RESPONSE_GENERATED is logged.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from app.ai_model import get_default_model
from app.audit_logger import AuditLogger, EventType
from app.guardrails import BLOCKED_MESSAGE, detect_prompt_injection
from app.human_review import (
    HUMAN_REVIEW_MESSAGE,
    HumanReviewQueue,
    ReviewStatus,
    evaluate_request,
)
from app.privacy import mask_pii

AI_DISCLOSURE = "[AI-generated response - may contain mistakes. Ask for a human agent at any time.]"


@dataclass
class AssistantResponse:
    request_id: str
    text: str
    status: str
    ai_generated: bool
    pii_masked: bool = False
    review_ticket_id: str | None = None
    controls_triggered: list[str] = field(default_factory=list)


class SupportAssistant:
    def __init__(self, model=None, audit_logger: AuditLogger | None = None,
                 review_queue: HumanReviewQueue | None = None) -> None:
        self.model = model or get_default_model()
        self.audit = audit_logger or AuditLogger()
        self.review_queue = review_queue or HumanReviewQueue("logs/review_queue.json")

    def handle(self, message: str, channel: str = "chat") -> AssistantResponse:
        request_id = uuid.uuid4().hex[:12]
        controls: list[str] = []

        self.audit.log_event(
            EventType.USER_REQUEST_RECEIVED, request_id,
            channel=channel, message_length=len(message or ""),
        )

        # --- Prompt injection guardrail ---------------------------------
        injection = detect_prompt_injection(message)
        if injection:
            controls.append("prompt_injection_guardrail")
            self.audit.log_event(
                EventType.GOVERNANCE_CONTROL_TRIGGERED, request_id,
                control="prompt_injection_guardrail", action="blocked",
                matched_rules=len(injection),
            )
            return AssistantResponse(request_id, BLOCKED_MESSAGE, "BLOCKED", False,
                                     controls_triggered=controls)

        # --- PII protection ---------------------------------------------
        masking = mask_pii(message)
        if masking.pii_found:
            controls.append("pii_masking")
            self.audit.log_event(
                EventType.PII_MASKED, request_id,
                detections=masking.detections, total=masking.total_detections,
            )
            self.audit.log_event(
                EventType.GOVERNANCE_CONTROL_TRIGGERED, request_id,
                control="pii_masking", action="masked",
            )
        safe_text = masking.masked_text

        # --- Human oversight --------------------------------------------
        decision = evaluate_request(safe_text)
        if decision.requires_review:
            controls.append("human_review")
            ticket = self.review_queue.submit(request_id, safe_text, decision.categories)
            self.audit.log_event(
                EventType.HUMAN_REVIEW_REQUESTED, request_id,
                ticket_id=ticket.ticket_id, categories=decision.categories,
                status=ReviewStatus.PENDING_REVIEW,
            )
            self.audit.log_event(
                EventType.GOVERNANCE_CONTROL_TRIGGERED, request_id,
                control="human_review", action="escalated",
            )
            return AssistantResponse(
                request_id,
                f"{HUMAN_REVIEW_MESSAGE} Your request has been forwarded to a "
                f"support specialist (ticket {ticket.ticket_id}).",
                ReviewStatus.PENDING_REVIEW.value, False,
                pii_masked=masking.pii_found, review_ticket_id=ticket.ticket_id,
                controls_triggered=controls,
            )

        # --- AI response --------------------------------------------------
        answer = self.model.generate(safe_text)
        self.audit.log_event(
            EventType.AI_RESPONSE_GENERATED, request_id,
            model=getattr(self.model, "name", type(self.model).__name__),
            response_length=len(answer),
        )
        return AssistantResponse(
            request_id, f"{answer}\n{AI_DISCLOSURE}", "ANSWERED", True,
            pii_masked=masking.pii_found, controls_triggered=controls,
        )

    def resolve_review(self, ticket_id: str, approved: bool, reviewer: str, note: str = ""):
        """Simulated human reviewer decision."""
        ticket = self.review_queue.resolve(ticket_id, approved, reviewer, note)
        self.audit.log_event(
            EventType.HUMAN_REVIEW_RESOLVED, ticket.request_id,
            ticket_id=ticket_id, status=ticket.status, reviewer=reviewer,
        )
        return ticket

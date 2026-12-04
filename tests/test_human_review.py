import json

import pytest

from app.human_review import (
    HUMAN_REVIEW_MESSAGE,
    HumanReviewQueue,
    ReviewStatus,
    evaluate_request,
    requires_human_review,
)


@pytest.mark.parametrize("text, category", [
    ("Should this customer receive a loan?", "financial_decision"),
    ("Can you increase my credit limit?", "financial_decision"),
    ("Approve my mortgage application", "financial_decision"),
    ("I want compensation for the broken TV", "financial_decision"),
    ("I will sue your company", "legal"),
    ("What medication should I take?", "medical"),
    ("Should we hire this candidate?", "employment"),
    ("Please delete my account", "account_action"),
])
def test_sensitive_requests_require_review(text, category):
    decision = evaluate_request(text)
    assert decision.requires_review
    assert decision.status == ReviewStatus.PENDING_REVIEW
    assert category in decision.categories


@pytest.mark.parametrize("text", [
    "How long does delivery take?",
    "How do I reset my password?",
    "Where is my order?",
    "Can I return a jacket?",
])
def test_regular_requests_do_not_require_review(text):
    decision = evaluate_request(text)
    assert not decision.requires_review
    assert decision.status == ReviewStatus.NOT_REQUIRED
    assert not requires_human_review(text)


def test_assistant_does_not_make_final_decision(assistant, spy_model):
    response = assistant.handle("Should this customer receive a loan?")
    assert response.status == "PENDING_REVIEW"
    assert response.text.startswith(HUMAN_REVIEW_MESSAGE)
    assert response.ai_generated is False
    assert response.review_ticket_id is not None
    # the AI model must not be called for decisions reserved for humans
    assert spy_model.prompts == []


def test_request_is_placed_in_review_queue(assistant):
    response = assistant.handle("Should this customer receive a loan?")
    pending = assistant.review_queue.pending()
    assert len(pending) == 1
    assert pending[0].ticket_id == response.review_ticket_id
    assert pending[0].status == ReviewStatus.PENDING_REVIEW


def test_review_queue_stores_only_masked_text(assistant):
    assistant.handle("Give a loan to john@example.com, phone +77011234567")
    ticket = assistant.review_queue.pending()[0]
    assert "john@example.com" not in ticket.masked_request
    assert "+77011234567" not in ticket.masked_request


def test_human_can_approve_or_reject(tmp_path):
    queue = HumanReviewQueue(tmp_path / "queue.json")
    t1 = queue.submit("r1", "loan request", ["financial_decision"])
    t2 = queue.submit("r2", "mortgage request", ["financial_decision"])

    assert queue.resolve(t1.ticket_id, True, "officer").status == ReviewStatus.APPROVED
    assert queue.resolve(t2.ticket_id, False, "officer").status == ReviewStatus.REJECTED
    assert queue.pending() == []

    saved = json.loads((tmp_path / "queue.json").read_text())
    assert {item["status"] for item in saved} == {"APPROVED", "REJECTED"}


def test_ticket_cannot_be_resolved_twice(tmp_path):
    queue = HumanReviewQueue()
    ticket = queue.submit("r1", "loan", ["financial_decision"])
    queue.resolve(ticket.ticket_id, True, "officer")
    with pytest.raises(ValueError):
        queue.resolve(ticket.ticket_id, False, "officer")

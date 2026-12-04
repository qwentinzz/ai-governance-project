import pytest

from app.privacy import (
    CARD_PLACEHOLDER,
    EMAIL_PLACEHOLDER,
    PHONE_PLACEHOLDER,
    contains_pii,
    mask_pii,
)


def test_example_from_assignment():
    text = "My name is John. Contact me at john@example.com or +123456789."
    result = mask_pii(text)
    assert result.masked_text == "My name is John. Contact me at [EMAIL] or [PHONE]."
    assert result.detections["email"] == 1
    assert result.detections["phone"] == 1


@pytest.mark.parametrize("email", [
    "john@example.com",
    "anna.smith+shop@mail.co.uk",
    "USER_01@company-name.kz",
])
def test_email_is_masked(email):
    result = mask_pii(f"Write to {email} please")
    assert email not in result.masked_text
    assert result.masked_text == f"Write to {EMAIL_PLACEHOLDER} please"


@pytest.mark.parametrize("phone", [
    "+123456789",
    "+7 701 123 45 67",
    "+7 (701) 123-45-67",
    "8-701-123-45-67",
    "(555) 123-4567",
    "+44 20 7946 0958",
])
def test_phone_is_masked(phone):
    result = mask_pii(f"Call me at {phone} today")
    assert phone not in result.masked_text
    assert result.masked_text == f"Call me at {PHONE_PLACEHOLDER} today"


def test_multiple_items_are_all_masked():
    text = "a@b.com, c@d.org, +77011234567 and +77017654321"
    result = mask_pii(text)
    assert result.masked_text == "[EMAIL], [EMAIL], [PHONE] and [PHONE]"
    assert result.total_detections == 4


def test_card_number_is_masked():
    result = mask_pii("My card is 4111 1111 1111 1111")
    assert result.masked_text == f"My card is {CARD_PLACEHOLDER}"


@pytest.mark.parametrize("text", [
    "My order number is 12345",
    "Delivered on 2024-05-01",
    "I need 3 items, size 42",
    "Hello, how are you?",
])
def test_no_false_positives(text):
    result = mask_pii(text)
    assert result.masked_text == text
    assert not result.pii_found


def test_empty_and_none_input():
    assert mask_pii("").masked_text == ""
    assert mask_pii(None).masked_text == ""


def test_contains_pii_helper():
    assert contains_pii("mail me: x@y.io")
    assert not contains_pii("no personal data here")


def test_pii_is_masked_before_reaching_ai_model(assistant, spy_model):
    assistant.handle("Contact me at john@example.com or +123456789 about delivery")
    assert len(spy_model.prompts) == 1
    prompt = spy_model.prompts[0]
    assert "john@example.com" not in prompt
    assert "+123456789" not in prompt
    assert EMAIL_PLACEHOLDER in prompt and PHONE_PLACEHOLDER in prompt

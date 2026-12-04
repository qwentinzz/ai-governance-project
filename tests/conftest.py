import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.assistant import SupportAssistant  # noqa: E402
from app.audit_logger import AuditLogger  # noqa: E402
from app.human_review import HumanReviewQueue  # noqa: E402


class SpyModel:
    """Fake AI model that records every prompt it receives."""

    name = "spy-model"

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "Mock answer."


@pytest.fixture
def spy_model():
    return SpyModel()


@pytest.fixture
def audit_logger(tmp_path):
    return AuditLogger(tmp_path / "audit.jsonl")


@pytest.fixture
def assistant(spy_model, audit_logger, tmp_path):
    return SupportAssistant(
        model=spy_model,
        audit_logger=audit_logger,
        review_queue=HumanReviewQueue(tmp_path / "review_queue.json"),
    )

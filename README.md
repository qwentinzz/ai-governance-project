# Laboratory Work 7 — Practical AI Governance Implementation

![AI Governance Checks](../../actions/workflows/governance-checks.yml/badge.svg)

An AI-powered **customer support assistant** extended with AI governance controls:
PII protection, human oversight, audit logging, prompt-injection guardrail, a risk
register, a governance policy and automated checks in GitHub Actions.

## Project structure

```
ai-governance-project/
├── app/
│   ├── ai_model.py        # AI backends: offline mock (default) or OpenAI (if OPENAI_API_KEY is set)
│   ├── assistant.py       # request pipeline with all governance controls
│   ├── privacy.py         # PII detection and masking (email, phone, card)
│   ├── human_review.py    # human oversight rules, PENDING_REVIEW status, review queue
│   ├── audit_logger.py    # JSON Lines audit log with timestamps, secret redaction
│   └── guardrails.py      # prompt-injection guardrail
├── governance/
│   ├── risk-register.csv
│   └── ai-governance-policy.md
├── tests/
│   ├── test_privacy.py
│   ├── test_human_review.py
│   └── test_audit_logging.py
├── .github/workflows/governance-checks.yml
├── main.py
└── requirements.txt
```

## Original vs. modified application

The git history contains two versions:

| Commit | Description |
|---|---|
| 1 | *Original* assistant: the raw user message goes straight to the AI model (`git show HEAD~1:app/assistant.py`) |
| 2 | *Modified* assistant with governance controls |

```bash
git diff HEAD~1 HEAD -- app/assistant.py
```

## Request pipeline

```
user message
   │
   ├─► audit: USER_REQUEST_RECEIVED
   ├─► prompt-injection guardrail ──(match)──► BLOCKED  + GOVERNANCE_CONTROL_TRIGGERED
   ├─► PII masking (email/phone/card) ──► PII_MASKED + GOVERNANCE_CONTROL_TRIGGERED
   ├─► human review rules ──(match)──► PENDING_REVIEW ticket, AI NOT called
   │                                   + HUMAN_REVIEW_REQUESTED
   └─► AI model (masked text only) ──► answer + "AI-generated" label
                                       + AI_RESPONSE_GENERATED
```

## Run locally

```bash
pip install -r requirements.txt
python main.py --demo      # scripted demonstration of every control
python main.py             # interactive chat
python -m pytest -v        # all tests
cat logs/audit.jsonl       # audit log
```

Optional real LLM: `export OPENAI_API_KEY=...` (never commit the key). Without it the
offline mock model is used, so tests and CI need no secrets.

## Demonstrating a failing pipeline

```bash
git checkout -b demo-failing-check
# break PII masking, e.g. in app/privacy.py change EMAIL_PLACEHOLDER = "[EMAIL]" to "[MAIL]"
git commit -am "Demo: break PII masking"
git push -u origin demo-failing-check   # open a Pull Request -> the workflow turns red
```

Deleting `governance/risk-register.csv` on that branch also fails the pipeline.

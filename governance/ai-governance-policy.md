# AI Governance Policy — Customer Support Assistant

| Item | Value |
|---|---|
| System | AI-powered customer support assistant |
| Version | 1.0 |
| Policy owner | AI Governance Officer |
| Review cycle | Every 6 months or after any significant incident or model change |
| Reference frameworks | NIST AI RMF 1.0 (Govern, Map, Measure, Manage), ISO/IEC 42001, responsible AI principles |

> This policy describes practical controls implemented in the application. It is not a formal certification or a statement of full legal compliance with NIST AI RMF, ISO/IEC 42001 or the EU AI Act.

## 1. Purpose and Scope

**Purpose.** The assistant answers routine customer questions for an online store: delivery and order tracking, returns, account access and general information. It reduces waiting time for customers and workload for support staff.

**Intended use.**
- Informational answers to common support questions.
- Collecting a customer request and passing it to a human agent when needed.

**Out of scope (prohibited uses).**
- Making final decisions on loans, credit, refunds above standard policy, compensation, legal disputes, medical questions, employment or account closure.
- Accessing or disclosing data about other customers.
- Any use outside customer support.

**Scope of this policy.** All components in this repository: `app/` (application and controls), `governance/` (risk register and this policy), `tests/` and the CI pipeline `.github/workflows/governance-checks.yml`. Risks are tracked in [`risk-register.csv`](risk-register.csv).

## 2. Data Protection

- **Masking before the model.** Every user message passes through `app/privacy.py` *before* it is sent to the AI model. The following are replaced with placeholders:
  - e-mail addresses → `[EMAIL]`
  - phone numbers (7–15 digits, international and local formats) → `[PHONE]`
  - payment card numbers (Luhn-valid) → `[CARD]`
- **Data minimisation.** Only the masked text is used after the masking step — for the model call and in the human review queue.
- **Logs.** The audit log never stores raw request text; it stores lengths, counts, IDs and categories. Values are PII-masked, and fields named like `password`, `api_key`, `token`, `secret` are replaced with `[REDACTED]`.
- **Secrets.** API keys are read from environment variables (`OPENAI_API_KEY`) or GitHub Secrets and are never committed. `.env` and log files are excluded via `.gitignore`.
- **Retention.** Audit logs are kept for 90 days, review tickets for 1 year, then deleted.
- **Verification.** `tests/test_privacy.py` checks detection and masking and that the model only receives masked text.

## 3. Human Oversight

Human review is required when a request matches any of these categories (rules in `app/human_review.py`):

| Category | Examples of triggers |
|---|---|
| Financial decisions | loan, credit limit, mortgage, instalment plan, large/full refund, compensation, investment, write-off |
| Legal | lawsuit, sue, lawyer, legal action, court, GDPR complaint |
| Medical | diagnosis, medication, dosage, symptoms |
| Employment | hire, fire, dismissal, terminate employee/contract |
| Account actions | delete/close/block account, unblock |

**Workflow.**
1. The assistant does **not** call the AI model and does **not** give a decision.
2. The customer receives: *"This request requires human review."* with a ticket number.
3. A ticket with status `PENDING_REVIEW` is created in the review queue (masked text only).
4. A qualified employee resolves the ticket as `APPROVED` or `REJECTED` with a note.
5. Both the request and the decision are recorded in the audit log.

Customers can ask for a human agent at any time. Trigger rules are reviewed quarterly by the Head of Customer Operations.

## 4. Transparency

- Every AI-generated answer ends with the label: *"[AI-generated response - may contain mistakes. Ask for a human agent at any time.]"*
- The chat greeting states that the user is talking to an AI assistant.
- Responses that come from the human-review workflow or a security block are not labelled as AI answers, and the response object carries `ai_generated = false`.
- This policy and the list of review triggers are available to customers on request.

## 5. Audit Logging

Events are written by `app/audit_logger.py` to `logs/audit.jsonl` (one JSON object per line). Each record contains `timestamp` (UTC, ISO-8601), `event_type`, `request_id` and sanitised `details`.

| Event type | When it is recorded |
|---|---|
| `USER_REQUEST_RECEIVED` | A message is received (channel, message length) |
| `PII_MASKED` | PII was detected and masked (counts per category) |
| `HUMAN_REVIEW_REQUESTED` | A request was escalated (ticket ID, categories, `PENDING_REVIEW`) |
| `HUMAN_REVIEW_RESOLVED` | A reviewer approved or rejected a ticket |
| `AI_RESPONSE_GENERATED` | The model produced an answer (model name, answer length) |
| `GOVERNANCE_CONTROL_TRIGGERED` | Any control acted: `pii_masking`, `human_review`, `prompt_injection_guardrail` |

Not recorded: passwords, API keys, tokens, raw message text, unmasked personal data. Access to logs is limited to the security and governance team.

## 6. Incident Reporting

**What to report:** PII leakage, harmful or clearly wrong AI answers, successful prompt injection, a sensitive request that was not escalated, a failed governance pipeline on the main branch, unauthorised access to logs.

**How to report:**
1. Employees: open a GitHub Issue with the label `ai-incident` (do **not** include personal data — refer to the `request_id`) and notify the AI Governance Officer.
2. Customers: through the support form or by asking the assistant for a human agent.
3. Security vulnerabilities: privately to the Security Engineer (not in public issues).

**Response process:**

| Severity | Example | Initial response |
|---|---|---|
| High | PII leaked, decision made without human review | within 24 hours; affected control may be switched off and requests routed to humans |
| Medium | repeated wrong answers, guardrail bypass without data exposure | within 3 business days |
| Low | wording issues, false positives in masking | next planned release |

After resolution: root-cause analysis using the audit log, fix plus a regression test, update of `risk-register.csv` and, if needed, this policy.

## 7. Automated Verification

`.github/workflows/governance-checks.yml` runs on every push and pull request. It fails if `risk-register.csv` or `ai-governance-policy.md` is missing or if any PII, human-review or audit-logging test fails. Merging to `main` requires a passing pipeline.

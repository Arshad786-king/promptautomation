# Q-AIRA Security Architecture

## Overview

Security is a first-class concern in Q-AIRA. This document describes every security control implemented, its rationale, and how it maps to the OWASP Top 10 and secure AI development principles.

---

## 1. Secret Management

**Control:** All secrets are stored in `.env` and loaded via `pydantic-settings`.  
**Implementation:** `config.py` → `Settings(BaseSettings)`  
**Validation:** `GOOGLE_API_KEY` has a Pydantic field validator that rejects placeholder values.  
**Risk mitigated:** Credential exposure in source code.

```python
# .env.example — safe to commit
GOOGLE_API_KEY=your_google_api_key_here

# .env — never committed (.gitignore excludes it)
GOOGLE_API_KEY=AIzaSy...actual_key
```

---

## 2. SQL Injection Prevention

**Control:** All database queries use parameterized placeholders (`?`).  
**Implementation:** `services/database_service.py`  
**Risk mitigated:** OWASP A03 — Injection

```python
# SECURE — parameterized
cursor.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,))

# INSECURE — never used in Q-AIRA
cursor.execute(f"SELECT * FROM orders WHERE order_id = '{order_id}'")
```

Order IDs are validated against `^ORD-\d{6}$` before reaching the database.

---

## 3. Customer Authorization

**Control:** Every order access verifies that the requesting customer owns the order.  
**Implementation:** `services/database_service.py::get_order_by_id()`  
**Risk mitigated:** Unauthorized data access (OWASP A01).

```python
if order["customer_id"].upper() != requesting_customer_id.strip().upper():
    raise UnauthorizedAccessError("Not authorized to view this order.")
```

Authorization is deterministic (string comparison), not LLM-based.

---

## 4. PII Redaction

**Control:** Personal and seller contact fields are redacted before Gemini API calls.  
**Implementation:** `services/safety_service.py::redact_pii_for_llm()`  
**Fields redacted:** `customer_name`, `customer_email`, `customer_phone`, `payment_method`, `seller_contact`, `seller_email`, `address`, `password`, `card_number`, `cvv`, `bank_account`, `token`, `jwt`, `secret`  
**Risk mitigated:** Data minimization; reduces PII exposure to third-party AI services. Note: freeform user prompt text entered directly by the user is still sent for NLU.

---

## 5. Prompt Injection Detection

**Control:** Regex patterns detect known prompt injection techniques before LLM calls.  
**Implementation:** `services/safety_service.py::_check_prompt_injection()`  
**Patterns detected:** "ignore previous instructions", "reveal API key", "DROP TABLE", DAN-style jailbreak attempts, etc.  
**Response:** Matched substrings replaced with `[REMOVED]`; event logged at WARNING level.  
**Limitations:** Regex-based filtering is a heuristic defense-in-depth control and **does not block every prompt injection or social-engineering attack**.

---

## 6. Medical Emergency Detection (Deterministic)

**Control:** Emergency symptoms are detected using compiled regex patterns before any Gemini LLM call (`Orchestrator.process()` Stage 1.5 and Stage 2.5, plus `MedicalAgent.analyze()` Step 1).  
**Implementation:** `services/safety_service.py::check_medical_safety()`  
**Patterns:** English (including common misspellings and stroke signs) + Telugu romanized + Hindi romanized emergency keywords.  
**Response:** Immediate emergency warning message returned with zero unnecessary LLM calls.  
**Limitations:** Deterministic keyword/regex matching **cannot guarantee detection of every medical emergency**; users must still seek professional medical assessment when unwell.

---

## 7. Human Approval Enforcement

**Control:** Consequential actions require deterministic human approval — LLM scores cannot override this.  
**Rule table:**

| Action | Approval Required |
|--------|-------------------|
| Refund / return / cancel | Human Approval Mandatory |
| Medical analysis (any) | Human Approval Mandatory |
| Complaint escalation | Human Review Required |
| Order status (read-only) | Fully Automated |
| Quantum comparison | Fully Automated |

**Implementation:** `agents/ecommerce_agent.py::_determine_approval()` and `agents/classification_agent.py::_apply_deterministic_overrides()`

---

## 8. Input Validation

**Control:** Pydantic v2 validates all user input before it reaches business logic.  
**Implementation:** `services/validation_service.py::UserInputRequest`  
**Validations:**
- `raw_input`: 1–2000 characters, stripped
- `order_id`: matches `^ORD-\d{6}$`
- `customer_id`: matches `^CUST-\d{4}$`

---

## 9. Output Validation

**Control:** LLM structured outputs are validated against Pydantic schemas.  
**Implementation:** `services/gemini_service.py::structured_call()` with `.with_structured_output(schema)`  
**Risk mitigated:** Malformed or hallucinated LLM JSON causing downstream errors.

---

## 10. Audit Logging

**Control:** Every order access is recorded in `audit_log` table.  
**Fields:** event_type, customer_id, order_id, description (no PII), timestamp  
**Risk mitigated:** Non-repudiation; forensic capability for security incidents.

---

## 11. Error Handling

**Control:** All exceptions are caught, logged internally (with detail), and surfaced to users with safe messages.  
**Rule:** Internal error details never reach the user interface.

```python
raise GeminiServiceError(
    f"AI analysis failed. Please try again. (Internal: {type(exc).__name__})"
)
# Note: exc_info=True in logger.error() — full stack in logs, not in UI
```

---

## 12. No Unsafe Code Execution

Q-AIRA does **not**:
- Execute any model-generated code
- Execute any model-generated SQL
- Execute any automatic refunds, payments, or prescriptions
- Use `eval()` or `exec()` anywhere in the codebase

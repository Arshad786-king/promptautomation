# Q-AIRA Testing Documentation

## Overview

Q-AIRA uses `pytest` for all automated tests. Tests are split into two categories:

1. **Deterministic tests** — run without any API key; test business logic, security, and validation rules
2. **Integration tests** — require `GOOGLE_API_KEY`; test full pipeline with real Gemini calls

---

## Running Tests

```bash
# All deterministic tests (no API key needed)
pytest tests/ -v -k "not integration"

# Specific modules
pytest tests/test_security.py -v
pytest tests/test_classification.py -v
pytest tests/test_medical.py -v
pytest tests/test_ecommerce.py -v
pytest tests/test_validation.py -v
```

---

## Test Coverage by Module

### test_classification.py
| Test Class | Coverage |
|------------|----------|
| `TestDomainDetection` | Keyword-based routing for all domains + fallback |
| `TestDeterministicOverrides` | Medical/high-criticality caps and rules |
| `TestClassificationScoreRanges` | Valid range enforcement; invalid values rejected |

### test_security.py
| Test Class | Coverage |
|------------|----------|
| `TestSQLInjectionPrevention` | 7 SQL injection payloads rejected by validator |
| `TestPromptInjectionDetection` | 6 injection patterns detected; normal input not flagged |
| `TestOrderIDValidation` | Valid/invalid format enforcement |
| `TestCustomerAuthorization` | Auth pass/fail + case insensitivity |
| `TestPIIRedaction` | Email, phone, payment redacted; non-PII preserved |
| `TestMedicalEmergencyDetection` | English + Telugu + Hindi emergency patterns |

### test_medical.py
| Test Class | Coverage |
|------------|----------|
| `TestEmergencyDetection` | 9 emergency scenarios; non-emergency false positives checked |
| `TestMedicalRiskEngine` | Severity formula; label assignment; score caps; clamping |

### test_ecommerce.py
| Test Class | Coverage |
|------------|----------|
| `TestReturnEligibility` | Not delivered; pending payment; within 7 days; beyond 7 days |
| `TestApprovalRecommendation` | Refund/return/complaint/status/COD scenarios |
| `TestOrderIDValidation` | Valid formats; 6 invalid formats rejected |

### test_validation.py
| Test Class | Coverage |
|------------|----------|
| `TestUserInputRequest` | Valid; stripped; empty; too long; valid/invalid IDs |
| `TestFreeTextSanitization` | Null bytes; truncation; normal text preserved |

---

## Risk Formula Verification

The risk engine uses:

```
severity = likelihood × impact        (range: 1–25)
overall  = min(100, (Σ severity / (n × 25)) × 100)
```

This is tested in `test_medical.py::TestMedicalRiskEngine`:
- `likelihood=4, impact=5` → `severity=20` ✅
- `severity=25` → label `Critical` ✅
- Overall score always in `[0, 100]` ✅
- Out-of-range likelihood/impact clamped to `[1, 5]` ✅

---

## Security Test Evidence

All security tests in `test_security.py` are deterministic and pass without an API key:

```
PASSED tests/test_security.py::TestSQLInjectionPrevention::test_order_id_rejects_sql_injection
PASSED tests/test_security.py::TestPromptInjectionDetection::test_prompt_injection_detected
PASSED tests/test_security.py::TestCustomerAuthorization::test_unauthorized_access
PASSED tests/test_security.py::TestPIIRedaction::test_email_redacted
PASSED tests/test_security.py::TestMedicalEmergencyDetection::test_emergency_symptoms_detected
```

---

## Notes

- All tests in `tests/` can be run without a Gemini API key except integration tests
- Tests do not write to production databases — they use in-memory or test DB instances where needed
- Emergency detection tests cover English, Telugu romanized, and Hindi romanized inputs

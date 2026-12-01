# Q-AIRA — Final Engineering Code Audit

**Audit Date:** 1 December 2026  
**Project Directory:** `C:\Users\Mahammad arshad\.gemini\antigravity\scratch\Q-AIRA`  
**Repository:** `https://github.com/Arshad786-king/promptautomation`  
**Scope:** Complete inspection of `app.py`, `config.py`, `agents/`, `services/`, `database/`, `schemas/`, `prompts/`, `dashboard/`, `tests/`, `docs/`, `requirements.txt`, `.env.example`, `.gitignore`, and `README.md`.

---

## Executive Summary

The codebase is modular and already implements strong baseline controls (parameterized SQL queries, customer ID authorization, PII redaction before LLM calls, Pydantic v2 schemas, and deterministic risk scoring). However, inspecting the actual runtime execution flow revealed **7 substantive functional, safety, testing, and documentation defects**, including **1 critical medical safety ordering flaw** and **2 disconnected UI-to-backend data flows**.

This document records every issue identified prior to remediation and tracks its implementation and verification status.

---

## Baseline Test Execution (Before Fixes)

Command: `python -m pytest -v`  
Baseline result: **92 passed, 2 failed** (94 total):
- `tests/test_config.py::TestSettingsDefaults::test_default_model` — FAILED (`config.py` changed default model to `gemini-3.5-flash-lite`, test still expected `gemini-2.0-flash`).
- `tests/test_config.py::TestGetSettingsError::test_missing_key_raises_configuration_error` — FAILED (`.env` file exists on disk beside `config.py`, so clearing `os.environ` did not prevent `Settings()` from reading `.env`).

---

## Detailed Issue Registry

### Issue 1 — Medical Emergency Detection Runs After LLM Calls (CRITICAL)

- **File & Function:** `agents/orchestrator.py::Orchestrator.process()` (lines 112–190), `agents/medical_agent.py::MedicalAgent.analyze()` (lines 71–105), `services/safety_service.py` (lines 23–56)
- **What is wrong:**
  1. `Orchestrator.process()` executes `LanguageAgent.analyze()` (LLM call #1) and `ClassificationAgent.classify()` (LLM call #2) before routing to `_handle_medical()` -> `MedicalAgent.analyze()`, where `check_medical_safety()` is finally invoked.
  2. If `LanguageAgent` fails or sets `is_ambiguous=True` (e.g., short or non-standard emergency phrasing), `Orchestrator.process()` returns early in Stage 3 (`requires_clarification=True`) without ever running emergency detection.
  3. Inside `MedicalAgent.analyze()`, even when `check_medical_safety()` detects an emergency (`is_emergency=True`), Step 3 still invokes `self._gemini.text_call(MEDICAL_SYSTEM_PROMPT, user_message)` (LLM call #3), and `Orchestrator.process()` Stage 6 still invokes `ReportAgent.generate()` (LLM call #4).
  4. `_EMERGENCY_PATTERNS` in `services/safety_service.py` misses common misspellings (e.g., `cant breath`, `cheast pain`, `unconcious`) and stroke/critical warning signs (`slurred speech`, `face droop`).
- **Why it is a problem:** Medical emergency handling violates deterministic safety principles if it waits on LLM latency, fails on LLM unavailability, or incurs unnecessary API calls before warning the user to seek immediate medical help.
- **Required change:**
  1. Run deterministic `check_medical_safety()` immediately after `UserInputRequest` validation (before any LLM call) in `Orchestrator.process()`.
  2. Also run `check_medical_safety()` on `normalized_english` immediately after `LanguageAgent` (in case non-English script was translated into an emergency symptom) before classification/domain LLMs.
  3. When an emergency is detected (in either `Orchestrator.process()` or `MedicalAgent.analyze()`), short-circuit immediately with deterministic emergency warning guidance, `"Immediate Hospital Visit Recommended"`, `"Human Approval Mandatory"`, and deterministic risk/report output — making zero unnecessary LLM calls and disallowing any LLM override.
  4. Expand `_EMERGENCY_PATTERNS` conservatively for common misspellings and stroke/cardiac/respiratory warning signs without creating false positives on mild non-emergency queries.
  5. Clearly document that keyword matching cannot guarantee detection of every emergency.
- **Implementation Status:** Implemented (Phase 2).
- **Verification Method:** Unit and orchestrator regression tests using mocked Gemini clients asserting zero Gemini calls on detected emergencies (`mock_gemini.structured_call.assert_not_called()`, `mock_gemini.text_call.assert_not_called()`), plus English, Telugu Romanized, Hindi Romanized, misspelled, and non-emergency test cases.

---

### Issue 2 — Medical `duration` and `severity` Disconnected From Orchestrator and MedicalAgent (HIGH)

- **File & Function:** `app.py::_render_medical()` (lines 545–601), `agents/orchestrator.py::Orchestrator.process()` & `_handle_medical()`, `agents/medical_agent.py::MedicalAgent.analyze()`
- **What is wrong:**
  1. `app.py` collects `duration` and `severity` from `st.selectbox`, then calls `orchestrator.process(raw_input=symptoms, response_language=response_language)` without passing either value.
  2. `Orchestrator.process()` and `_handle_medical()` have no parameters for `duration` or `severity` and pass neither to `MedicalAgent.analyze()`.
  3. `MedicalAgent.analyze()` does not validate or normalize missing/unexpected `duration`/`severity` values (`None`, `""`, invalid strings, non-strings) and ignores them in risk scoring, confidence capping, automation percentage, and `final_decision`.
  4. `app.py::_render_medical()` hardcodes `risk_score=70, readiness_score=25` in `render_score_gauges()` instead of displaying computed values from `domain_result`.
  5. `app.py::_render_medical()` does not pass `task_type="medical"`, causing medical queries lacking words in `_MEDICAL_KEYWORDS` (e.g., `"acne on my skin"`) to route to `"general"` -> `QuantumAgent`.
- **Why it is a problem:** User-selected symptom severity (`Very Severe`, `Severe`) and duration (`Chronic`, `More than 2 weeks`) have zero effect on system analysis or risk decisions, violating medical safety expectations and misleading users.
- **Required change:**
  1. Pass `duration`, `severity`, and `task_type="medical"` from `app.py` -> `Orchestrator.process()` -> `_handle_medical()` -> `MedicalAgent.analyze()`, preserving optional defaults for backward compatibility.
  2. Add deterministic validation/normalization for `duration` and `severity` in `MedicalAgent.analyze()`, handling missing (`None`, `""`) and unexpected/invalid values safely without crashing and recording normalization warnings.
  3. Make `severity` and `duration` meaningfully adjust risk severity/score, conservative `ai_confidence`, conservative `automation_percentage`, and `final_decision` (e.g., `"Very Severe"` triggers `"Immediate Hospital Visit Recommended"`; `"Severe"` enforces at least `"Doctor Consultation Recommended"`).
  4. Update `app.py::_render_medical()` to render computed `risk_report.overall_risk_score` and `automation_readiness_score`.
- **Implementation Status:** Implemented (Phase 3).
- **Verification Method:** Unit tests proving `duration` and `severity` propagate through `Orchestrator` to `MedicalAgent`, affect `final_decision`, risk scores, and confidence, and handle missing/invalid values safely.

---

### Issue 3 — Quantum Criticality `levels` Selection Disconnected From Orchestrator and QuantumAgent (HIGH)

- **File & Function:** `app.py::_render_quantum()` (lines 635–652), `agents/orchestrator.py::Orchestrator.process()` (lines 144–153), `agents/quantum_agent.py::QuantumAgent.compare()` (lines 33–121)
- **What is wrong:**
  1. `app.py::_render_quantum()` collects `levels = st.multiselect(...)` but calls `orchestrator.process(raw_input=user_request, response_language=response_language)` without passing `levels`.
  2. Empty `levels` (`[]`) is not handled safely in `app.py`, and in `QuantumAgent.compare()`, `levels = criticality_levels or CRITICALITY_LEVELS` treats `[]` as falsy and silently analyzes all 3 levels.
  3. `QuantumAgent.compare()` always returns all three keys (`Low`, `Medium`, `High`) in `ai_suitability_scores` and `quantum_suitability_scores`, and `_fallback_comparison()` always outputs all 3 sections regardless of `levels`.
  4. `_render_quantum()` does not pass `task_type="quantum"`, so custom prompts without explicit keywords could misroute.
- **Why it is a problem:** Selecting a single criticality level (e.g., `["Low"]`) still runs/renders all 3 levels, and deselecting all levels fails to warn the user.
- **Required change:**
  1. Handle empty `levels` explicitly in `app.py::_render_quantum()` with a clear validation warning before invoking the orchestrator, and handle `criticality_levels=[]` / invalid level names safely in `QuantumAgent.compare()`.
  2. Pass `criticality_levels=levels` and `task_type="quantum"` from `app.py` -> `Orchestrator.process()` -> `QuantumAgent.compare()`.
  3. Filter `ai_suitability_scores`, `quantum_suitability_scores`, and `_fallback_comparison()` strictly to the selected levels.
- **Implementation Status:** Implemented (Phase 4).
- **Verification Method:** Tests covering `["Low"]`, `["Medium"]`, `["High"]`, multi-level combinations, empty `[]`, invalid level inputs, and orchestrator propagation.

---

### Issue 4 — `LanguageAgent` Disguises Gemini API Failures as User Ambiguity (HIGH)

- **File & Function:** `agents/language_agent.py::LanguageAgent.analyze()` (lines 74–89), `agents/orchestrator.py::Orchestrator.process()` (lines 112–124), `schemas/task_schema.py::LanguageAnalysis`, `prompts/language_prompt.py`
- **What is wrong:**
  1. When `GeminiServiceError` occurs (e.g., 404 model unavailable, 503 overloaded, network timeout, rate limit), `LanguageAgent.analyze()` returns `is_ambiguous=True` with `clarification_question="Could you please rephrase your request?"`.
  2. `Orchestrator.process()` Stage 3 interprets `is_ambiguous=True` as user ambiguity and displays `"🤔 Clarification needed: Could you please rephrase your request?"` instead of surfacing an AI service error or executing deterministic domain fallback.
  3. `prompts/language_prompt.py` did not explicitly instruct Gemini to handle noisy Romanized Telugu/Hindi + English typos (e.g., `"naa order were can i know"`) as clear domain intent rather than marking them ambiguous.
- **Why it is a problem:** Users see a misleading "rephrase your request" message during API failures (observed directly in user screenshot for `"naa order were can i know"`).
- **Required change:**
  1. Add `service_error: bool = False` and `error_message: Optional[str] = None` to `LanguageAnalysis`.
  2. On `GeminiServiceError` in `LanguageAgent.analyze()`, set `is_ambiguous=False`, `clarification_question=None`, `service_error=True`, and populate `error_message` safely without exposing secrets.
  3. In `Orchestrator.process()`, when `language_analysis.service_error` is `True`: allow domain-specific tabs (`ecommerce` with order/customer IDs, `medical`, `quantum`) to degrade gracefully using their deterministic logic and fallbacks, while returning a clear `success=False` AI service error for ambiguous `"auto"` universal queries.
  4. Clarify Romanized code-switched typo normalization in `prompts/language_prompt.py`.
- **Implementation Status:** Implemented (Phase 5).
- **Verification Method:** Mocked `GeminiServiceError` tests in `Orchestrator` and `LanguageAgent` verifying `requires_clarification` is `False` and `error_message` accurately reports AI unavailability.

---

### Issue 5 — LangChain API Configuration, Timeout, Retry & Conversation History Gaps (MEDIUM)

- **File & Function:** `services/gemini_service.py` (`_build_llm`, `structured_call`, `text_call`, `conversation_call`), `config.py::Settings`
- **What is wrong:**
  1. `_build_llm()` does not configure `timeout` or disable duplicate internal `max_retries` alongside `@retry` from `tenacity`, and `_RETRYABLE` does not handle transient Google `ServerError` (503) or rate-limit errors vs permanent `404`/`401` errors cleanly.
  2. `structured_call()` does not guard against `None` returns from `.with_structured_output()`, which LangChain can return if model output fails parsing or safety filtering.
  3. `conversation_call()` silently omits `"ai"` entries in `conversation_history` instead of wrapping them in `AIMessage`.
  4. `config.py::Settings.db_path_resolved` resolves relative paths against the current working directory (`Path(self.db_path).resolve()`) rather than `_PROJECT_ROOT`.
  5. `Settings.google_api_key` and `session_secret` lack `repr=False`, allowing `repr(settings)` to include secret values in memory/debug output.
  6. `app.py::_get_orchestrator()` caches `(None, error)` permanently with `@st.cache_resource` if initialisation fails on first load.
- **Why it is a problem:** Unbounded timeouts, wasted retries on permanent 404/401 failures, missing `AIMessage` history, `None` dereference risk on malformed LLM responses, CWD-dependent DB path resolution, and secret exposure in `repr(Settings)`.
- **Required change:**
  1. Add `gemini_timeout_seconds` in `config.py`, pass `timeout` and `max_retries=1` in `_build_llm()`, add transient rate-limit/503 retryable handling, check `result is None` in `structured_call()`, and append `AIMessage` in `conversation_call()`.
  2. Anchor relative `db_path_resolved` to `_PROJECT_ROOT` and mark `google_api_key` and `session_secret` with `repr=False`.
  3. Cache only successful `Orchestrator` creation in `app.py`.
- **Implementation Status:** Implemented (Phase 5 & Phase 7).
- **Verification Method:** Unit tests on `GeminiService` (mocking `ChatGoogleGenerativeAI`), timeout/rate-limit/None-response/invalid-response error paths, `Settings` `repr` check, and `db_path_resolved` check.

---

### Issue 6 — Security & Privacy Refinements (MEDIUM)

- **File & Function:** `services/safety_service.py::redact_pii_for_llm()`, `services/database_service.py::get_order_by_id()`, `agents/classification_agent.py::_detect_domain()`, `agents/ecommerce_agent.py`
- **What is wrong:**
  1. `redact_pii_for_llm()` lists `"seller_contact"` in `_REDACT_FIELDS`, whereas `database_service.get_order_by_id()` returns `"seller_email"` and `"customer_name"`; thus `seller_email` and `customer_name` were sent unredacted to Gemini.
  2. `database_service.get_order_by_id()` relies solely on callers for `order_id` format validation and could accept empty `requesting_customer_id` cleanly only because string equality fails.
  3. `classification_agent.py::_MEDICAL_KEYWORDS` omits common clinical terms (`skin`, `rash`, `allergy`, `tablet`, `diabetes`, `asthma`, `ear`, `eye`, `bone`, `joint`, `fracture`, `blood pressure`, `cancer`, `side effect`), risking misrouting to `"general"` -> `QuantumAgent`.
  4. `ecommerce_agent.py::EcommerceAgent.analyze()` does not return `"automation_percentage"` in its dict, causing `app.py` to fall back to `TaskClassification.automation_percentage` even when `_determine_approval()` overrides to `"Human Approval Mandatory"`.
- **Why it is a problem:** Unnecessary PII exposure (`seller_email`, `customer_name`) to Gemini, misrouted medical queries in Universal Task Analyzer, and inconsistent automation percentage vs approval recommendation in e-commerce UI.
- **Required change:**
  1. Add `"seller_email"`, `"customer_name"`, `"address"`, `"secret"`, `"token"`, `"jwt"` to `_REDACT_FIELDS` in `redact_pii_for_llm()`.
  2. Validate `order_id` and `requesting_customer_id` defensively inside `get_order_by_id()` while preserving existing exception types (`OrderNotFoundError`/`UnauthorizedAccessError`/`ValueError`).
  3. Expand `_MEDICAL_KEYWORDS` cleanly while preserving `quantum > medical > ecommerce` precedence and `task_type` hints.
  4. Return a rule-consistent `automation_percentage` from `EcommerceAgent.analyze()`.
- **Implementation Status:** Implemented (Phase 7).
- **Verification Method:** `test_security.py`, `test_classification.py`, `test_ecommerce.py` regression tests.

---

### Issue 7 — Failing Config Tests & Inaccurate Documentation Claims (MEDIUM)

- **File:** `tests/test_config.py`, `README.md`, `docs/security.md`
- **What is wrong:**
  1. `tests/test_config.py::TestSettingsDefaults::test_default_model` expects `"gemini-2.0-flash"` instead of `"gemini-3.5-flash-lite"`.
  2. `tests/test_config.py::TestGetSettingsError::test_missing_key_raises_configuration_error` fails whenever `.env` exists locally because `Settings()` still reads `_ENV_FILE`.
  3. `README.md` uses unsupported claims (`"production-ready"`, `"zero SQL injection risk"`), lists `gemini-2.0-flash`, uses `<your-repo-url>` instead of `https://github.com/Arshad786-king/promptautomation`, uses `.venv\Scripts\activate` instead of `.\venv\Scripts\activate`, lacks screenshots, and lacks explicit documentation of regex prompt-injection and keyword emergency detection limitations.
- **Why it is a problem:** Baseline test suite fails (`2 failed`), setup instructions can fail on Windows, and over-claimed security/medical guarantees misrepresent actual system capabilities.
- **Required change:** Update `tests/test_config.py` deterministically, rewrite `README.md` accurately per Phase 8, and note limitations in `docs/security.md`.
- **Implementation Status:** Implemented (Phase 6 & Phase 8).
- **Verification Method:** Full `python -m pytest -v` run and manual inspection of `README.md`.

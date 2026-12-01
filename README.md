# Q-AIRA — Quantum-Aware Intelligent Risk Analyzer

> **SelfAttention.in Prompt Automation Challenge @ ANITS**  
> Repository: [https://github.com/Arshad786-king/promptautomation](https://github.com/Arshad786-king/promptautomation)  
> Target Submission: 4 December 2026

---

## 1. Project Introduction

**Q-AIRA** (Quantum-Aware Intelligent Risk Analyzer) is a modular, multi-agent AI governance prototype built with Python, Google Gemini, LangChain, SQLite, Plotly, and Streamlit. It evaluates automation feasibility, operational/safety risks, and mitigation strategies across three criticality domains while enforcing deterministic safety overrides for medical emergencies and consequential financial/order actions.

---

## 2. Problem Statement

Deploying generative AI across real-world workflows raises three core governance questions:
1. **Medium Criticality (E-Commerce):** Can AI assist with order tracking, complaint triage, and return eligibility analysis safely without exposing personal data or executing unauthorized refunds?
2. **High Criticality (Medical):** Is it safe to automate medical assistance, and what deterministic guardrails must supersede LLM responses?
3. **Cross-Criticality (AI vs Quantum Computing):** Where does classical AI succeed today compared to current quantum computing hardware, and where are quantum claims merely theoretical?

---

## 3. Objectives

- Provide multilingual natural-language understanding (English, Telugu, Hindi, Tamil, and Romanized mixed-language inputs).
- Route requests across **E-Commerce**, **Medical Advisory**, and **AI vs Quantum Comparison** domains with deterministic business and safety overrides.
- Execute deterministic medical emergency screening **before** calling external LLMs so emergency warnings are never delayed by API latency or failures.
- Enforce customer ID authorization, parameterized SQL queries, and PII redaction before passing order data to Gemini.
- Score risks deterministically (`Severity = Likelihood × Impact`) and synthesize structured 20-section reports with interactive Plotly visualizations.

---

## 4. Main Features

- **Universal Task Analyzer:** Classifies criticality (`Low` / `Medium` / `High`), automation percentage, confidence, and human approval requirements.
- **E-Commerce Intelligence (`Task 1`):** Retrieves order, seller, delivery, complaint, return, and feedback records from SQLite after customer authorization checks, computes return eligibility deterministically, and clearly separates `[DB FACT]` from `[AI ANALYSIS]`.
- **Medical Advisory (`Task 2`):** Educational-only symptom information with pre-LLM deterministic emergency detection, duration and severity context forwarding, conservative confidence caps (≤ 40%), and mandatory human approval.
- **AI vs Quantum Comparison (`Task 3`):** Interactive multi-select comparison strictly scoped to user-selected criticality levels (`Low`, `Medium`, `High`) with balanced NISQ-era limitations.
- **Deterministic Risk Engine:** Computes per-risk severity (`1–25`), normalized overall risk score (`0–100`), category breakdowns, and mitigation tables.
- **Report Export:** Generates 20-section structured summaries exportable as TXT and JSON.

---

## 5. System Architecture

```text
User Input (Streamlit Dashboard — app.py)
  │
  ▼
Input Validation (services/validation_service.py — Pydantic v2)
  │
  ▼
Pre-LLM Deterministic Emergency Check (services/safety_service.py)
  ├──► [Emergency Detected] ──► Immediate Emergency Warning + MedicalAgent (Zero LLM calls)
  │
  ▼ [No Emergency]
Language Understanding Agent (agents/language_agent.py)
  │
  ▼
Post-Normalization Emergency Check (services/safety_service.py)
  │
  ▼
Task Classification Agent (agents/classification_agent.py + Deterministic Overrides)
  │
  ├──► E-Commerce Agent (agents/ecommerce_agent.py) ──► SQLite (database_service.py) ──► Risk Engine
  ├──► Medical Agent (agents/medical_agent.py)       ──► Duration/Severity Policy     ──► Risk Engine
  └──► Quantum Agent (agents/quantum_agent.py)       ──► Level-Filtered Comparison
  │
  ▼
Report Agent (agents/report_agent.py) ──► 20-Section Report & Plotly Dashboard
```

---

## 6. Multi-Agent Architecture (Verified Against Source Code)

Q-AIRA coordinates **seven specialized agent classes** under a central `Orchestrator` (`agents/orchestrator.py`):

1. **`LanguageAgent` (`agents/language_agent.py`):** Runs prompt-injection screening (`check_input_safety`), normalizes multilingual or Romanized code-switched text into structured `LanguageAnalysis` via Gemini, and surfaces API failures explicitly as `service_error` rather than masking outages as user ambiguity.
2. **`ClassificationAgent` (`agents/classification_agent.py`):** Combines deterministic keyword domain detection (respecting explicit UI `domain_hint`s) with Gemini `TaskClassification` structured output, then applies non-negotiable overrides (`_apply_deterministic_overrides`).
3. **`EcommerceAgent` (`agents/ecommerce_agent.py`):** Calls `get_order_by_id` (parameterized SQL + authorization check), redacts PII via `redact_pii_for_llm`, requests Gemini analysis on redacted operational fields, and determines return eligibility and human approval rules deterministically.
4. **`MedicalAgent` (`agents/medical_agent.py`):** Validates/normalizes `duration` and `severity`, runs `check_medical_safety` before any LLM request (short-circuiting emergencies with zero LLM calls), scales risk/confidence/decision floors by severity and duration, and appends mandatory medical disclaimers.
5. **`QuantumAgent` (`agents/quantum_agent.py`):** Validates user-selected `criticality_levels`, handles empty selections safely without calling Gemini, filters suitability scores strictly to selected levels, and enforces balanced NISQ-era scientific accuracy.
6. **`RiskAgent` (`agents/risk_agent.py`):** Wraps `services/risk_engine.py` (`build_risk_report`) to calculate aggregate severity scores and optionally enriches risk registries with a structured Gemini mitigation narrative.
7. **`ReportAgent` (`agents/report_agent.py`):** Synthesizes language, classification, domain, risk, and quantum outputs into a 20-section report using `REPORT_SYSTEM_PROMPT`, with deterministic fallback (`_fallback_report`) if Gemini is unavailable.

---

## 7. Technology Stack

| Component | Technology | Notes |
|-----------|-----------|-------|
| Primary AI Model | Google Gemini (`gemini-3.5-flash-lite` default) | Configurable via `.env` (`GEMINI_MODEL`) |
| AI Orchestration | LangChain (`langchain-google-genai==4.5.3`) | `ChatGoogleGenerativeAI`, `ChatPromptTemplate`, `.with_structured_output()` |
| User Interface | Streamlit (`>=1.61.1`) | 8-section governance dashboard |
| Visualizations | Plotly (`>=6.9.0`) | Gauges, grouped bar charts, category severity charts |
| Validation | Pydantic v2 (`>=2.13.4`) & `pydantic-settings` | Input/output schema validation and `.env` loading |
| Database | SQLite (Python `sqlite3` stdlib) | Sample 8-table e-commerce schema + audit log |
| Retry / Resilience | `tenacity` (`>=8.2.0`) | Transient timeout/503/429 retries without retrying 404/401 |
| Automated Testing | `pytest` (`>=8.0.0`) | 131 mocked and deterministic tests |

---

## 8. Installation Instructions (Windows)

### Prerequisites
- Python 3.11+ (verified on Python 3.14.6)
- Git
- Google Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)

### Steps

```powershell
# 1. Clone the repository
git clone https://github.com/Arshad786-king/promptautomation.git
cd promptautomation

# 2. Create and activate a virtual environment (Windows PowerShell)
python -m venv venv
.\venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create .env from template
copy .env.example .env
# Edit .env and set GOOGLE_API_KEY=<your-real-api-key>

# 5. Initialise and seed the SQLite sample database
python database/seed_data.py
```

---

## 9. Environment Configuration

Copy `.env.example` to `.env` (located beside `app.py` and `config.py`):

```env
GOOGLE_API_KEY=your_google_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_TEMPERATURE=0.3
GEMINI_MAX_OUTPUT_TOKENS=4096
GEMINI_TIMEOUT_SECONDS=30.0
DB_PATH=database/qaira.db
LOG_LEVEL=INFO
RATE_LIMIT_RPM=60
SESSION_SECRET=change_this_to_a_random_secret_string
```

- `config.py` resolves `.env` and relative `db_path` against the project root regardless of working directory.
- Never commit `.env` or real API keys (`.env` is excluded in `.gitignore`).

---

## 10. Running the Application

```powershell
python -m streamlit run app.py
```

Open `http://localhost:8501` in your browser.

### Sample E-Commerce Test Records

| Order ID | Customer ID | Scenario |
|----------|-------------|----------|
| `ORD-100001` | `CUST-1001` | Delivered — 5-star feedback |
| `ORD-100002` | `CUST-1002` | In Transit |
| `ORD-100003` | `CUST-1003` | Late delivery + complaint + approved return |
| `ORD-100004` | `CUST-1004` | Processing — COD pending |
| `ORD-100008` | `CUST-1008` | Wrong product complaint |

---

## 11. Running Automated Tests

All automated tests run cleanly without incurring Gemini API costs (external LLM calls are mocked where applicable):

```powershell
python -m pytest -v
```

Test suites:
- `tests/test_classification.py` — domain routing and deterministic overrides
- `tests/test_config.py` — `.env` resolution, placeholder rejection, secret masking
- `tests/test_ecommerce.py` — return eligibility, approval rules, order ID validation
- `tests/test_medical.py` — emergency keyword/misspelling detection, duration/severity handling, zero-LLM emergency bypass
- `tests/test_quantum.py` — criticality level selection, empty selection safety, fallback scoping
- `tests/test_security.py` — SQL injection rejection, prompt injection flagging, authorization, PII redaction
- `tests/test_validation.py` — Pydantic `UserInputRequest` and sanitization
- `tests/test_orchestrator_and_services.py` — end-to-end mocked orchestrator, DB authorization/audit log, Gemini error handling, ReportAgent fallback
- `tests/test_app_ui.py` — Streamlit `AppTest` verification of all 8 sections and interactive controls

---

## 12. Security Measures & Limitations

| Control | Implementation | Limitation / Honest Scope |
|---------|---------------|---------------------------|
| Secret management | `pydantic-settings` loading `.env`, `repr=False` on sensitive fields | Requires protecting `.env` permissions on host OS |
| SQL injection mitigation | Parameterized SQLite queries (`?` placeholders) + regex ID allowlists (`ORD-\d{6}`, `CUST-\d{4}`) | Reduces SQL injection risk significantly; relies on maintaining parameterized patterns in future changes |
| Customer authorization | Exact case-insensitive `customer_id` comparison before order exposure (`database_service.py`) | Demo uses user-supplied session Customer ID rather than full password/OAuth authentication |
| PII redaction | `redact_pii_for_llm()` redacts `customer_name`, `customer_email`, `customer_phone`, `seller_email`, `payment_method`, credentials | Freeform user prompt text supplied directly by the user is still forwarded to Gemini |
| Prompt injection defense | Regex pattern matching and substring removal (`_check_prompt_injection`) | Regex detection is defense-in-depth only and **cannot block every adversarial prompt attack** |
| Audit logging | Non-PII order access events written to `audit_log` | Local SQLite table only |

---

## 13. Medical Safety Limitations

- **Educational Purpose Only:** Q-AIRA does **not** diagnose conditions, prescribe medications, interpret diagnostic tests, or replace a licensed physician.
- **Emergency Detection Scope:** `services/safety_service.py` executes deterministic regex matching before LLM invocation so recognized cardiac, respiratory, stroke, bleeding, and Romanized Telugu/Hindi emergency inputs immediately display a warning without waiting for an LLM. However, **keyword/pattern matching cannot guarantee detection of every medical emergency** (atypical wording, severe misspellings, or unsupported scripts may not match). Anyone experiencing concerning symptoms must seek professional medical evaluation immediately.
- **Human Oversight:** All medical outputs enforce `"Human Approval Mandatory"` and cap `automation_percentage` conservatively (0% on detected emergencies, ≤ 30% otherwise).

---

## 14. AI vs Quantum Computing Comparison

Q-AIRA avoids hype and separates current engineering reality from theoretical research:
- **Classical AI** handles everyday `Low` criticality automation well and serves as useful assistive tooling (with human oversight) for `Medium` and `High` criticality tasks.
- **Quantum Computing** remains in the NISQ (Noisy Intermediate-Scale Quantum) era with noisy qubits and error overhead. It is **not faster or better for every problem**; practical advantages are researched for narrow mathematical, cryptographic, combinatorial optimization, and quantum-chemistry simulations rather than general e-commerce or medical advisory workflows.

---

## 15. Application Screenshots

Screenshots directory: `docs/screenshots/`

> **Verification Note (1 December 2026):** Live UI rendering, all 8 navigation sections, medical duration/severity forwarding, emergency bypass, and quantum level selection were verified directly via Streamlit startup (`python -m streamlit run app.py`) and automated Streamlit `AppTest` (`tests/test_app_ui.py`). Automated browser screenshots into `docs/screenshots/` could not be captured in this environment because Chrome remote debugging (`DevToolsActivePort`) was unavailable for the browser automation agent. Once you open `http://localhost:8501` locally (or enable Chrome remote debugging), save screenshots into `docs/screenshots/`.

---

## 16. Repository & Additional Documentation

- **GitHub Repository:** [https://github.com/Arshad786-king/promptautomation](https://github.com/Arshad786-king/promptautomation)
- **Audit Report:** [docs/FINAL_CODE_AUDIT.md](docs/FINAL_CODE_AUDIT.md)
- **Implementation Report:** [docs/FINAL_IMPLEMENTATION_REPORT.md](docs/FINAL_IMPLEMENTATION_REPORT.md)
- **Architecture:** [docs/architecture.md](docs/architecture.md)
- **Security Details:** [docs/security.md](docs/security.md)
- **Testing Guide:** [docs/testing.md](docs/testing.md)

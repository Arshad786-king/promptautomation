# Q-AIRA — Quantum-Aware Intelligent Risk Analyzer

> **SelfAttention.in Prompt Automation Challenge @ ANITS**  
> Team Submission | Deadline: 4 December 2026

---

## 📌 Project Introduction

**Q-AIRA** (Quantum-Aware Intelligent Risk Analyzer) is a production-ready, multi-agent AI governance platform that evaluates whether and how safely artificial intelligence can automate tasks across three criticality levels. It provides structured risk analysis, multilingual input understanding, and scientifically accurate AI-vs-quantum comparison — all built on Google Gemini, LangChain, and Streamlit.

---

## 🎯 Problem Statement

Automation with AI creates questions of feasibility, risk, and responsibility:
- Can medium-criticality tasks like e-commerce be safely automated?
- Is it responsible to automate high-criticality medical tasks with AI?
- How does classical AI compare to quantum computing across all criticality levels?

Q-AIRA answers all three questions with structured analysis, real data retrieval, and mandatory human oversight for consequential decisions.

---

## 📋 Hackathon Task Mapping

| Task | Criticality | Q-AIRA Module |
|------|-------------|---------------|
| E-Commerce Automation | Medium | `agents/ecommerce_agent.py` + SQLite DB |
| Medical AI Automation | High | `agents/medical_agent.py` + `services/safety_service.py` |
| AI vs Quantum Comparison | All | `agents/quantum_agent.py` |

---

## ✨ Features

### Core
- 🌐 **Multilingual input** — English, Telugu, Hindi, Tamil, romanized scripts, typos
- 🔍 **Universal task classification** — Low / Medium / High criticality
- 🛒 **E-commerce intelligence** — real SQLite order retrieval with authorization
- 🏥 **Medical advisory** — deterministic emergency detection (no LLM dependency)
- ⚛️ **AI vs Quantum comparison** — scientifically accurate across all levels
- ⚠️ **Risk analysis engine** — Severity = Likelihood × Impact (1–25)
- 📄 **20-section structured reports** — with TXT and JSON export
- 🤖 **Multi-agent orchestration** — 7 agents, shared Gemini service

### Security
- 🔐 Customer authorization before data access
- 🛡️ Parameterized SQL (zero SQL injection risk)
- 🔒 PII redaction before Gemini API calls
- 🚨 Prompt injection detection and sanitization
- 🚫 No automatic refunds, prescriptions, or consequential actions
- 👨‍⚕️ Human approval mandatory for all high-risk actions

---

## 🏗️ Architecture

```
User Input
  │
  ▼
Input Validation (Pydantic)
  │
  ▼
Language Agent (Gemini) ─── Multilingual NLU
  │
  ▼
Classification Agent (Gemini + Deterministic Rules)
  │
  ├──► E-Commerce Agent ──► SQLite DB ──► Risk Engine
  ├──► Medical Agent ──► Safety Service ──► Risk Engine
  └──► Quantum Agent ──► Comparison Engine
  │
  ▼
Report Agent (Gemini) ──► 20-Section Report
  │
  ▼
Streamlit Dashboard (Plotly Charts)
```

---

## 🛠️ Technologies

| Component | Technology | Version |
|-----------|-----------|---------|
| AI Model | Google Gemini | gemini-2.0-flash |
| Orchestration | LangChain | 0.3.x |
| Gemini Integration | langchain-google-genai | 4.5.3 |
| UI | Streamlit | 1.61.1+ |
| Charts | Plotly | 6.9.0+ |
| Validation | Pydantic | v2.13.4+ |
| Database | SQLite | stdlib |
| Testing | pytest | 8.0+ |
| PDF Export | ReportLab | 4.0+ |
| Env | python-dotenv | 1.0+ |
| Retry | tenacity | 8.2+ |

---

## ⚡ Installation

### Prerequisites
- Python 3.11+ (tested on 3.14.6)
- Google Gemini API key ([get one here](https://aistudio.google.com/app/apikey))

### Steps

```bash
# 1. Clone the repository
git clone <your-repo-url>
cd Q-AIRA

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Mac/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
copy .env.example .env
# Edit .env and set GOOGLE_API_KEY=your_actual_key

# 5. Initialise database (auto-seeds 20 orders)
python database/seed_data.py

# 6. Run the application
streamlit run app.py
```

---

## 🔑 Environment Setup

Copy `.env.example` to `.env` and configure:

```env
GOOGLE_API_KEY=your_google_api_key_here
GEMINI_MODEL=gemini-2.0-flash
GEMINI_TEMPERATURE=0.3
GEMINI_MAX_OUTPUT_TOKENS=4096
DB_PATH=database/qaira.db
LOG_LEVEL=INFO
RATE_LIMIT_RPM=60
```

> ⚠️ **Never commit `.env`**. It is excluded by `.gitignore`.

---

## 🗄️ Database Setup

The SQLite database is auto-initialised on first run. To seed manually:

```bash
python database/seed_data.py
```

**Sample test data:**

| Order ID | Customer ID | Scenario |
|----------|-------------|----------|
| ORD-100001 | CUST-1001 | Delivered — 5-star feedback |
| ORD-100003 | CUST-1003 | Late delivery + complaint + approved return |
| ORD-100002 | CUST-1002 | In Transit |
| ORD-100008 | CUST-1008 | Wrong product complaint |
| ORD-100004 | CUST-1004 | Processing — COD pending |

---

## ▶️ Running the Application

```bash
streamlit run app.py
```

Navigate to `http://localhost:8501` in your browser.

### Dashboard Sections

| Section | Description |
|---------|-------------|
| 🏠 Overview | Platform capabilities and architecture |
| 🔍 Task Analyzer | Universal analysis — any domain, any language |
| 🛒 E-Commerce | Order lookup with authorization + AI analysis |
| 🏥 Medical Advisory | Educational health info + emergency detection |
| ⚛️ AI vs Quantum | 3-level suitability comparison |
| ⚠️ Risk & Mitigation | Risk registry and severity charts |
| 📄 Reports | Report structure guide + export |
| ℹ️ System Info | Config, stack, security checklist |

---

## 💬 Example Usage

### E-Commerce Query (Telugu)
```
Input:  "Naa order delivery eppudu vastundi?"
Order ID: ORD-100002
Customer ID: CUST-1002
```

### Medical Query (English)
```
Input:  "I have a severe headache and dizziness for 3 days"
```

### Quantum Comparison
```
Input:  "Compare AI and quantum computing for high criticality medical tasks"
```

---

## 🔒 Security Measures

| Measure | Implementation |
|---------|---------------|
| Secret management | `.env` via `pydantic-settings` |
| SQL injection | Parameterized queries (`?` placeholders) |
| Authorization | Customer ID match before every order access |
| PII protection | `redact_pii_for_llm()` before Gemini calls |
| Prompt injection | Regex pattern detection + sanitization |
| Emergency detection | Deterministic keyword matching (no LLM) |
| Human oversight | Mandatory for medical, refunds, high-risk |
| Audit logging | Every order access logged to `audit_log` table |

---

## 🧪 Running Tests

```bash
# Install pytest (included in requirements.txt)
pip install pytest

# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_security.py -v
pytest tests/test_medical.py -v
pytest tests/test_classification.py -v
pytest tests/test_validation.py -v
pytest tests/test_ecommerce.py -v
```

Tests that run without an API key (deterministic tests):
- `test_security.py` — All pass
- `test_medical.py` — All pass
- `test_classification.py` — All pass
- `test_validation.py` — All pass
- `test_ecommerce.py` — All pass

LLM-dependent integration tests require `GOOGLE_API_KEY`.

---

## ⚠️ Known Limitations

1. Medical information is for educational purposes only — not medical advice
2. Quantum suitability scores are indicative estimates (2026 NISQ era)
3. AI confidence scores are model estimates, not scientifically validated measurements
4. Rate limiting is configured but not enforced with a persistent counter in this demo
5. PDF export requires `reportlab` — download as TXT or JSON is always available

---

## 🚀 Future Improvements

1. Voice input support for regional language users
2. Integration with real logistics APIs (Blue Dart, Delhivery) for live tracking
3. Federated learning for privacy-preserving medical AI
4. Persistent conversation history with database-backed session management
5. Real-time quantum algorithm benchmarking as quantum hardware matures
6. RBAC (Role-Based Access Control) for multi-user deployments
7. HIPAA/DPDP compliance audit trail
8. CI/CD pipeline with automated test gates

---

## 📂 Project Structure

```
Q-AIRA/
├── app.py                  # Streamlit dashboard
├── config.py               # Settings (pydantic-settings)
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── agents/                 # 7 LangChain agents
├── prompts/                # ChatPromptTemplate definitions
├── services/               # Gemini, DB, safety, risk, validation
├── schemas/                # Pydantic v2 models
├── database/               # SQLite init + 20-record seed data
├── dashboard/              # Plotly charts + Streamlit components
├── tests/                  # pytest test suite (deterministic)
└── docs/                   # Architecture, security, testing docs
```

---

## 📝 GitHub Submission Checklist

- [ ] All files committed
- [ ] `.env` excluded from repository (`.gitignore` enforced)
- [ ] `.env.example` included
- [ ] README complete
- [ ] Tests pass
- [ ] Application runs from fresh environment
- [ ] `main` branch is the submission branch
- [ ] Repository visibility set per hackathon requirements

---

## 📊 Evaluation Criteria Coverage

| Criterion | Coverage |
|-----------|----------|
| **Coding Style** | Type hints, docstrings, PEP 8, modular architecture |
| **Error Handling** | Gemini retry, DB fallback, Pydantic validation, user messages |
| **LangChain API** | `ChatGoogleGenerativeAI`, `ChatPromptTemplate`, `RunnableSequence`, `.with_structured_output()` |
| **Secure Coding** | Env secrets, parameterized SQL, auth checks, PII redaction, human approval |

---

*Q-AIRA v1.0.0 | Built for SelfAttention.in Prompt Automation Challenge @ ANITS*

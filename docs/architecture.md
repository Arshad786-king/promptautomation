# Q-AIRA System Architecture

## Multi-Agent Pipeline

```
┌─────────────────────────────────────────────────────────────┐
│                    Streamlit Dashboard                      │
│                       (app.py)                              │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                   Central Orchestrator                      │
│                  (agents/orchestrator.py)                   │
└──┬────────────┬───────────┬──────────────┬─────────────────┘
   │            │           │              │
   ▼            ▼           ▼              ▼
Language    Classification  Domain Agent  Report Agent
Agent       Agent           (routed)      (synthesis)
   │            │           │              │
   ▼            ▼           ├─ E-Commerce  │
Gemini      Gemini +        ├─ Medical     Gemini
            Deterministic   └─ Quantum
            Rules
                            │
                            ▼
                        Services Layer
                        ├─ GeminiService    (LangChain)
                        ├─ DatabaseService  (SQLite)
                        ├─ SafetyService    (Deterministic)
                        ├─ RiskEngine       (Formula-based)
                        └─ ValidationService (Pydantic)
```

## LangChain Component Usage

| Component | Usage |
|-----------|-------|
| `ChatGoogleGenerativeAI` | LLM provider (all agents) |
| `ChatPromptTemplate` | System + human message templates |
| `RunnableSequence` | `prompt | llm | parser` chains |
| `.with_structured_output(Model)` | Pydantic output parsing |
| `StrOutputParser` | Plain text extraction |
| `SystemMessage`, `HumanMessage` | Multi-turn conversation |

## Data Flow for E-Commerce Query

```
1. User enters: "Naa order delivery eppudu vastundi?" + ORD-100002 + CUST-1002
2. Input validated (Pydantic) → UserInputRequest
3. Prompt injection check → safe
4. LanguageAgent → Telugu detected → normalized: "When will my order be delivered?"
5. ClassificationAgent → domain=ecommerce, criticality=Medium
6. EcommerceAgent:
   a. validate_order_id("ORD-100002") → valid
   b. get_order_by_id("ORD-100002", "CUST-1002") → auth check passes → data
   c. redact_pii_for_llm(data) → email, phone redacted
   d. Gemini analysis on redacted data
   e. deterministic return eligibility check
   f. deterministic approval recommendation
7. RiskEngine → build_risk_report(default_ecommerce_risks())
8. ReportAgent → 20-section report (Gemini)
9. Dashboard renders: DB facts + risk charts + scores + report
```

## Security Decision Points

```
Input → [Injection Check] → [Pydantic Validation]
Order → [Format Check] → [DB Query (Parameterized)] → [Auth Check]
Data  → [PII Redaction] → [LLM Call]
Medical → [Emergency Keywords] → [LLM (educational only)]
Actions → [Deterministic Rules] → [Human Approval Enforcement]
```

## Risk Engine Formula

```
Severity = Likelihood (1-5) × Impact (1-5)        → Range: 1–25
Label:
  1–4   = Low
  5–9   = Medium
  10–16 = High
  17–25 = Critical

Overall Score = min(100, Σ(severity) / (n × 25) × 100)
```

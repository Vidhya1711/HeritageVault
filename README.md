# HeritageVault

**AI-Powered Heritage Preservation & Museum Intelligence Platform**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/Streamlit-App-red.svg)](https://streamlit.io)

HeritageVault is a Python + Streamlit museum intelligence platform that brings artifact records, risk assessment, conservation treatment management, exhibition readiness, restoration history, visitor analytics, and a database-grounded AI assistant into one dashboard. It is built on a validated SQLite database and a modular service/view architecture.

---

## Project Overview and Purpose

Museums often manage collection data in separate spreadsheets, notes, and systems. HeritageVault provides a single, read-focused workspace where staff can:

- review collection health and operational metrics,
- search and inspect artifact records,
- understand artifact risk through explainable scoring,
- assess exhibition readiness,
- monitor visitor trends and revenue,
- review restoration and conservation history,
- manage conservation treatments, schedules, assignments, and costs,
- ask natural-language questions grounded in database records.

The purpose of this project is to demonstrate a practical heritage-management system with clear data integrity, explainable logic, and a professional dashboard interface.

## Problem Statement

Heritage and museum teams commonly face:

- fragmented artifact, conservation, exhibition, and visitor information,
- limited visibility into which artifacts need urgent attention,
- manual and error-prone reporting,
- difficulty checking exhibition suitability before display,
- no simple way to ask questions across structured museum records.

HeritageVault addresses these issues by using one SQLite database as the source of truth and exposing the data through focused modules and analytics views.

## Objectives

- Provide a unified dashboard for museum collection intelligence.
- Store and validate museum data using a relational SQLite schema with foreign-key enforcement.
- Support searchable artifact catalog access with safe, parameterized queries.
- Provide an explainable risk score for artifacts (HeritageGuard).
- Assess exhibition readiness using condition, risk, conservation, restoration, and assignment data.
- Present visitor analytics and downloadable CSV reports.
- Present restoration and conservation timeline information.
- Manage conservation treatments, schedules, assignments, materials, and costs from real records.
- Provide an AI assistant that answers only from retrieved database records.
- Keep incomplete features clearly marked instead of pretending they are implemented.

## Key Features

- **Unified dashboard** with live collection metrics and database health status.
- **Smart artifact catalog** with keyword/category/condition/location/display/value filters and detail view.
- **HeritageGuard risk scoring** with transparent factor-by-factor explanations (deterministic heuristic, not AI).
- **Exhibition readiness assessment** with eligibility labels, factor explanations, conflicts, and recommendations.
- **Visitor intelligence** with metrics, trends, demographics, exhibition analytics, revenue analytics, and CSV export.
- **Restoration timeline** combining restoration and conservation events, follow-up visibility, and CSV export.
- **Conservation management** with a real-record dashboard, treatment planning and scheduling, status updates, conservator assignments, materials/cost records, and treatment history.
- **AI Heritage Assistant** that retrieves database rows, optionally uses Gemini when explicitly enabled, and falls back to a deterministic database-grounded answer when Gemini is unavailable.
- **Safe data handling**: parameterized SQL, input validation, no secrets in code, and privacy-aware prompt redaction.
- **Honest module status**: all eight modules are implemented and marked **Live**; no dummy records or placeholder workflows are presented as real data.

## Application Modules

| # | Module | Status | What it does |
|---|---|---|---|
| 1 | **Dashboard** | Implemented | Shows collection snapshot metrics, database health, and quick access to key module content. |
| 2 | **Smart Artifact Catalog** | Implemented | Searches and filters artifacts by keyword, category, condition, storage location, display status, and estimated value; shows artifact details. |
| 3 | **HeritageGuard** | Implemented | Calculates a deterministic 0–100 risk score from condition, inspection overdue status, restoration follow-up/status, open conservation treatments, and damage keywords. |
| 4 | **Conservation Management** | Implemented | Manages real conservation treatments: dashboard, planning/scheduling, status updates, conservator assignments, materials/cost records, and treatment history. |
| 5 | **Exhibition Intelligence** | Implemented | Evaluates artifact readiness for exhibition and provides eligibility, positive/negative factors, conflicts, and recommendations. |
| 6 | **Visitor Intelligence** | Implemented | Displays visitor metrics, trends, demographics, exhibition analytics, revenue analytics, visitor records, and CSV downloads. |
| 7 | **Restoration Timeline** | Implemented | Displays restoration/conservation timeline events, summaries, upcoming conservation, search/filter tools, and CSV export. |
| 8 | **AI Heritage Assistant** | Implemented | Answers user questions using retrieved database records. Uses Gemini only when configured and explicitly enabled; otherwise returns a deterministic grounded fallback. |

### Module Notes

- **HeritageGuard is not a machine-learning model.** It is an explainable rule-based scoring method designed for prioritisation.
- **The AI Assistant is not RAG and does not use embeddings or vector databases.** It retrieves relevant rows with SQL, builds a constrained prompt from those rows, validates citations, and can fall back to a database-only answer.
- **Conservation Management uses real records.** It reads existing conservation and artifact data and writes only when a user explicitly submits a scheduling or status-update form; no dummy records are generated. HeritageGuard, Exhibition Intelligence, Restoration Timeline, and the AI Assistant continue to use conservation records as read-only input.

## Technology Stack

The stack below reflects the actual project dependencies and source code.

| Category | Technology | Use in HeritageVault |
|---|---|---|
| Language | Python 3.12+ | Application logic, services, database access, tests |
| Web UI | Streamlit | Dashboard and module interface |
| Database | SQLite (`sqlite3`) | Local relational data storage |
| Data processing | pandas | Visitor trend/dataframe handling and tabular display support |
| Visualization | Plotly | Charts for risk, readiness, visitor trends, and revenue |
| AI SDK | `google-genai` | Optional Gemini API client for the AI assistant |
| Configuration | `python-dotenv` + Streamlit secrets | Loads local `.env` values or securely configured GitHub/Streamlit secrets |
| Image dependency | Pillow | Included runtime dependency |
| Testing | pytest | Automated tests for services, views, database, and navigation |

## System Architecture and Application Workflow

### Architecture

HeritageVault follows a simple layered structure:

1. **UI layer (Streamlit)**
   - `app.py` handles app startup, sidebar navigation, routing, dashboard rendering, and safe module loading.
   - `heritagevault/views/` contains module-specific view rendering.
   - `heritagevault/components.py` and `heritagevault/theme.py` provide reusable UI components and styling.

2. **Service layer**
   - `heritagevault/services/` contains business logic and data access; writes occur only through explicit user actions in Conservation Management.
   - Services return plain Python dictionaries/lists for the UI.
   - Catalog/overview/HeritageGuard services use `database.py` helpers; other services, including Conservation Management, use parameterized SQLite queries.

3. **Data layer**
   - `database.py` manages SQLite connections, schema creation, integrity checks, and query helpers.
   - `data/heritagevault.db` stores the application data.
   - `config.py` centralizes paths and environment-based settings.

4. **Optional AI layer**
   - `heritagevault/services/assistant.py` retrieves relevant rows from SQLite.
   - It builds a constrained prompt containing retrieved records.
   - If live Gemini is enabled and configured, it calls Gemini through `google-genai`.
   - If Gemini is unavailable/disabled, it returns a deterministic fallback answer.

### Workflow

```text
User
  -> Streamlit UI (app.py / module views)
  -> Service function (validation + business logic)
  -> SQLite database (parameterized query)
  -> Results returned to UI
  -> Charts/tables/cards rendered

AI Assistant question
  -> validate question
  -> retrieve matching database records
  -> build grounded context/citations
  -> Gemini enabled? yes: call Gemini | no: deterministic fallback
  -> answer shown with citations/status
```

## Project Folder Structure

```text
HeritageVault/
├── app.py                          # Main Streamlit application (routing, dashboard, catalog UI)
├── config.py                       # Paths, module metadata, Gemini/environment settings
├── database.py                     # SQLite schema, connection, validation, query helpers
├── seed_data.py                    # Deterministic sample data seeding
├── requirements.txt                # Runtime dependencies
├── requirements-dev.txt            # Development/test dependency include
├── .env.example                    # Local environment variable template
├── .streamlit/
│   └── secrets.toml.example        # GitHub/Streamlit Cloud secrets template
├── LICENSE                         # MIT license
├── README.md                       # Project documentation
├── data/
│   └── heritagevault.db            # SQLite database (local runtime data)
├── heritagevault/
│   ├── components.py               # Reusable UI HTML/components
│   ├── theme.py                    # Streamlit theme/CSS
│   ├── scrolling.py                # Shared request-based auto-scroll helper
│   ├── services/                   # Business logic and data access
│   │   ├── overview.py
│   │   ├── catalog.py
│   │   ├── heritage_guard.py
│   │   ├── conservation.py
│   │   ├── exhibition_readiness.py
│   │   ├── visitor_intelligence.py
│   │   ├── restoration_timeline.py
│   │   └── assistant.py
│   └── views/                      # Streamlit module views
│       ├── assistant.py
│       ├── conservation.py
│       ├── heritage_guard.py
│       ├── exhibition_readiness.py
│       ├── visitor_intelligence.py
│       └── restoration_timeline.py
├── scripts/
│   ├── init_db.py                  # Initialize/reset database
│   └── verify_db.py                # Database verification report
└── tests/                          # Pytest test suite
```

## Installation and Setup (Windows CMD)

Open **Command Prompt (`cmd.exe`)** and run the commands below from the project root unless stated otherwise.

### Prerequisites

- Windows 10/11
- Python 3.12+ installed and available as `python` in Command Prompt
- Git installed (needed to clone the repository)

### 1. Clone the repository

```cmd
cd /d %USERPROFILE%\Documents
git clone https://github.com/Vidhya1711/HeritageVault.git
cd HeritageVault
```

If you already have the project folder, open it directly:

```cmd
cd /d C:\Users\<YourName>\Documents\HeritageVault
```

### 2. Create and activate a virtual environment

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

After activation, the Command Prompt line starts with `(.venv)`.

### 3. Install dependencies

```cmd
python -m pip install --upgrade pip
pip install -r requirements.txt
```

For development/testing tools:

```cmd
pip install -r requirements-dev.txt
```

### 4. Create `.env` and enter your Gemini API key

Copy the example file, then open it in Notepad:

```cmd
copy .env.example .env
notepad .env
```

In `.env`, replace the empty key value with your own key:

```dotenv
GEMINI_API_KEY=your_real_key_here
ENABLE_LIVE_GEMINI=true
```

Save and close Notepad. The `.env` file stays on your computer and is excluded from Git.

### 5. Initialize the database (first run or reset)

```cmd
python scripts\init_db.py
```

Useful options:

```cmd
python scripts\init_db.py --skip-seed
python scripts\init_db.py --reset --yes
```

The runtime database is local data and is intentionally excluded from Git. A fresh clone requires this initialization step before launching the app.

## Run the Application

From the project root, with the virtual environment activated:

```cmd
streamlit run app.py
```

Streamlit will open the app in your browser (usually at `http://localhost:8501`).

## Configuration Instructions (Gemini API)

The AI assistant can run in two modes:

- **Gemini disabled / not configured**: returns a deterministic, database-grounded fallback answer.
- **Gemini enabled and configured**: sends a constrained prompt built from retrieved database rows.

A fresh GitHub checkout does **not** contain `.env`; it is excluded from Git by design. Configure the key securely using one of the two methods below. The sidebar text `Gemini: Key not set` means no plausible key was found in either the local environment or Streamlit secrets.

### Local checkout (`.env`)

1. In Command Prompt, run `copy .env.example .env`.
2. Open the file with `notepad .env`.
3. Replace `GEMINI_API_KEY=` with `GEMINI_API_KEY=your_real_key_here`.
4. Set `ENABLE_LIVE_GEMINI=true` only when you want live Gemini calls.
5. Save `.env`; it remains local only.

```dotenv
GEMINI_API_KEY=your_real_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_TEMPERATURE=0.2
GEMINI_MAX_OUTPUT_TOKENS=1200
AI_CONTEXT_ROW_LIMIT=40
ENABLE_LIVE_GEMINI=true
```

### GitHub / Streamlit Cloud (Streamlit secrets)

For a hosted GitHub deployment, add these keys in the Streamlit app's **Secrets** settings. For a local Streamlit run from a Git checkout, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in your own values.

```toml
GEMINI_API_KEY = "your_real_key_here"
GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_TEMPERATURE = 0.2
GEMINI_MAX_OUTPUT_TOKENS = 1200
AI_CONTEXT_ROW_LIMIT = 40
ENABLE_LIVE_GEMINI = true
```

`config.py` resolves settings in this order: process environment / local `.env` first, then Streamlit secrets. This keeps the existing local setup unchanged. To enable live answers, **both** a plausible key and `ENABLE_LIVE_GEMINI=true` are required; otherwise the assistant safely falls back.

### Important safety notes

- **Never commit `.env`, `.streamlit/secrets.toml`, or real API keys to GitHub.**
- `.env`, `.env.*`, and `.streamlit/secrets.toml` are ignored by `.gitignore`; the two `.example` templates are safe to commit.
- `config.py` is the only place that loads these values; the sidebar and Module 08 use the same `config.gemini_is_configured()` check.
- The assistant does not accept API keys from the browser UI.
- If no valid key is configured, the rest of the application still works.

## Testing and Verification

### Run tests

Run the full test suite:

```cmd
python -m pytest
```

Run selected tests (examples):

```cmd
python -m pytest tests/test_navigation.py tests/test_database.py -q
python -m pytest tests/test_catalog.py tests/test_heritage_guard_view.py -q
python -m pytest tests/test_visitor_intelligence.py tests/test_exhibition_readiness.py tests/test_digital_restoration_timeline.py -q
```

### Verify database

```cmd
python scripts\verify_db.py
```

### Local verification notes (this release)

The following checks were run in this workspace before publishing:

- `python -m py_compile` on the main application, services, and view modules: **passed**.
- Targeted regression suites for navigation, catalog, HeritageGuard, exhibition readiness, restoration timeline, Conservation Management, and Gemini configuration/secrets: **passed**.
- Fresh-clone check from the GitHub `main` branch: `python scripts\init_db.py` created and seeded the database, `python scripts\verify_db.py` passed, and all eight modules rendered successfully. Module 08 showed `Gemini live enabled` when a test key was supplied through `.env`; no live API request was made.
- Full suite: **385 passed, 5 failed**. The five failures are pre-existing fallback-message assertion mismatches in `tests/test_assistant.py`; all other tests, including conservation, exhibition, catalog, HeritageGuard, restoration, visitor, navigation, database, and Gemini secret-loading tests, passed.

No application-code workaround was applied to those five expected-message mismatches.

## Future Enhancements

- Add approval workflows and audit logging for conservation updates.
- Add create/update workflows with role-based access control.
- Add artifact image upload/management UI.
- Add export/report generation (PDF/Excel summaries).
- Add pagination and advanced filtering for large datasets.
- Add authentication and audit logging.
- Add deployment packaging (Docker/cloud deployment).
- Improve assistant retrieval quality with richer structured query support (without exposing secrets).

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.

## Acknowledgements

- Streamlit for the application framework.
- Plotly and pandas for analytics and visualization support.
- Google Gemini API (`google-genai`) for optional AI assistant responses.
- The museum and heritage preservation domain for the project inspiration.

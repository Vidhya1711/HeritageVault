# HeritageVault

**AI-Powered Heritage Preservation & Museum Intelligence Platform**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/release/python-31200/)
[![Streamlit](https://static.streamlit.io/badges/streamlit-badge white.svg)](https://streamlit.io)
[![Tests: 368 Passing](https://img.shields.io/badge/tests-368-passing-green.svg)](https://pytest.org)

---

## 📖 Project Overview

HeritageVault is a comprehensive, AI-powered museum intelligence platform that unifies artifact management, conservation tracking, exhibition readiness, restoration history, visitor analytics, and an AI heritage assistant into a single premium dashboard. Built with Python and Streamlit, it provides museum professionals with a modular, extensible system to preserve and manage cultural heritage collections.

> **Build Status** — Step 07: All 7 phases complete. 368/368 tests passing. Production database SHA-256 verified unchanged.

---

## 🎯 Problem Statement

Museums and heritage institutions struggle with fragmented workflows across disparate systems for artifact cataloging, conservation tracking, exhibition planning, restoration management, visitor analytics, and AI-powered visitor engagement. These silos lead to:

- Manual, error-prone data entry and tracking
- Lack of visibility into conservation risks and restoration timelines
- No centralized visitor analytics or satisfaction tracking
- Limited AI-powered insights grounded in museum data
- Inability to scale as collections grow

HeritageVault solves these problems by providing an integrated platform with a consistent museum design system, database-grounded AI, and read-only analytics — all built on a validated SQLite schema with foreign-key enforcement.

---

## 📊 Project Objectives

| Objective | Status |
|---|---|
| Modular project structure with 8 planned product modules | ✅ Complete |
| Validated SQLite schema with foreign-key enforcement | ✅ Complete |
| Premium museum-designed UI with consistent visual language | ✅ Complete |
| AI Heritage Assistant with database-grounded responses | ✅ Complete |
| Visitor analytics with trends, demographics, and CSV exports | ✅ Complete |
| HeritageGuard explainable risk scoring | ✅ Complete |
| Exhibition readiness intelligence | ✅ Complete |
| Restoration timeline with conservation records | ✅ Complete |

---

## ✨ Key Features

### Completed Modules (8 Planned)

| # | Module | Description |
|---|---|---|
| 01 | **Dashboard** | Live collection metrics, database health, restoration follow-ups, module roadmap |
| 02 | **Smart Artifact Catalog** | Search and explore 28 artifacts across 10 categories with filters, detail views, and grid display |
| 03 | **HeritageGuard** | Explainable risk scoring for conservation records with risk levels, explanations, and protective FK policies |
| 04 | **Exhibition Readiness** | Eligibility scoring, date conflict detection, recommendations for 6 exhibition programs |
| 05 | **Restoration Timeline** | Conservation records, 15 restoration records with follow-ups, upcoming activities, CSV exports |
| 06 | **Visitor Analytics** | Visitor metrics, daily/weekly/monthly trends, demographics, exhibition analytics, satisfaction, revenue |
| 07 | **AI Heritage Assistant** | Gemini-powered Q&A grounded strictly in database records (no RAG; says when info unavailable) |
| 08 | **Conservation Management** (conceptual) | Planned module for future development |

### Core Capabilities

- **Artifact Search & Filtering**: Keyword, category, condition, storage location, display status, estimated value range
- **Risk Assessment**: Explainable scoring for conservation records with protective database policies
- **Exhibition Eligibility**: Date conflict detection, status validation, eligibility recommendations
- **Visitor Analytics**: Aggregated metrics (visitors, people/sum, satisfaction, revenue), trends (daily/weekly/monthly), country distribution, ticket-type breakdown
- **CSV Exports**: Formula injection-protected exports (`_safe_csv_value` neutralizes `=`, `+`, `-`, `@` prefixes; `\r` removed)
- **Satisfaction Analytics**: Overall average, distribution pie charts, low-satisfaction indicators
- **Revenue Analytics**: Total revenue, average per visit, breakdowns by ticket type, exhibition, and date
- **Database Integrity**: `PRAGMA foreign_keys = ON`, `PRAGMA integrity_check`, `PRAGMA foreign_key_check` per connection
- **Gemini AI**: Strictly database-grounded (no RAG); retrieved rows as only factual context; explicit "unavailable" responses
- **Responsive UI**: HeritageVault design system (navy/gold/beige, Cormorant Garamond/Inter fonts)

---

## 🛠️ Technologies and Tools

| Category | Details |
|---|---|
| **Language** | Python 3.12+ |
| **UI Framework** | Streamlit |
| **Database** | SQLite with `PRAGMA foreign_keys = ON` |
| **Data Analysis** | Pandas |
| **Visualization** | Plotly (interactive bar, pie, line charts) |
| **AI/GenAI** | Google Gemini API (`gemini-2.5-flash`) |
| **CSS/Styling** | Custom theme (navy/gold/beige, Cormorant Garamond/Inter) |
| **HTML Components** | Reusable primitives (hero, metrics, panels, chips, sidebar, roadmap, footer) |
| **Testing** | Pytest (368 tests passing); tmp_path temporary databases |
| **Environment** | python-dotenv for safe API key management |
| **CSS** | Custom component library with CSS variables and responsive breakpoints |

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph Streamlit UI
        direction TB
        UI[Streamlit Pages]
        VI[View Modules]
        TH[Theme CSS]
        CP[Components HTML]
    end
    
    subgraph Application Layer
        direction TB
        AP[app.py Entry Point]
        SV[Service Modules]
    end
    
    subgraph Database Layer
        direction TB
        DB[(SQLite: heritagevault.db)]
    end
    
    subgraph AI Layer
        direction TB
        GEM[Gemini API]
    end
    
    UI --> AP
    AP --> SV
    AP --> VI
    AP --> TH
    AP --> CP
    
    SV --> DB
    VI --> DB
    
    AP --> GEM
    GEM -->|Database-grounded responses| VI
    
    style Streamlit fill:#e8f5ff,stroke:#1976d2,stroke-width:2px
    style SQLite fill:#fff3e0,stroke:#fb8c00,stroke-width:2px
    style Gemini fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
```

### Data Flow

1. **User interacts** with Streamlit sidebar/ widgets
2. **app.py** determines active module via `st.session_state.er_active_module`
3. **View module** renders UI and calls appropriate **service function**
4. **Service** performs business logic with **parameterized SQL** on SQLite
5. **Results** return to view; Streamlit renders metrics, charts, tables
6. **AI Assistant** sends retrieved rows to Gemini API; response grounded in database context only

### Module Boundaries

- **Service layer** (`heritagevault/services/`): All business logic, database queries, data aggregation
- **View layer** (`heritagevault/views/`): Streamlit UI rendering, user interaction, chart construction
- **Shared**: `heritagevault/theme.py` (CSS), `heritagevault/components.py` (HTML primitives), `config.py` (settings)

---

## 📁 Project Folder Structure

```
HeritageVault/
├── app.py                          # Streamlit entry point (navigation, hero, metrics, module rendering)
├── config.py                       # Paths, Gemini settings, module registry, env vars
├── database.py                     # SQLite schema, PRAGMA FK, integrity/FK validation, helpers
├── requirements.txt                # Runtime dependencies
├── requirements-dev.txt            # Test dependencies
├── .env.example                    # Environment template (no real secrets)
├── .gitignore                      # Excludes venv, pcache, .env, DB files, uploads
├── README.md                     # Project documentation
├── data/
│   ├── heritagevault.db            # Local SQLite database (git-ignored)
│   └── uploads/                    # Artifact imagery uploads (git-keep protected)
├── heritagevault/
│   ├── __init__.py                 # Package init
│   ├── theme.py                    # Navy/gold/beige design system (400+ lines CSS)
│   ├── components.py               # Reusable HTML primitives (hero, metrics, panels, chips)
│   └── services/
│       ├── __init__.py             # Service-layer map for future modules
│       ├── overview.py             # Landing-page read-only analytics
│       ├── catalog.py              # Artifact search and filtering
│       ├── exhibition_readiness.py # Eligibility scoring and recommendations
│       ├── heritage_guard.py       # Explainable risk scoring
│       ├── restoration_timeline.py # Conservation records and follow-ups
│       └── visitor_intelligence.py # Visitor analytics, trends, demographics, CSV exports
└── tests/
    ├── test_database.py            # Schema, FK, constraint and seeding tests
    ├── test_catalog.py             # Artifact search and filter tests
    ├── test_heritage_guard.py      # Risk assessment tests
    ├── test_exhibition_readiness.py# Eligibility scoring tests
    ├── test_digital_restoration_timeline.py # Restoration records tests
    └── test_visitor_intelligence.py # 52 tests (trends, demographics, CSV, metrics)
```

---

## 🚀 Installation & Setup (Windows)

### 1. Prerequisites

- Windows 10/11
- Python 3.12+ installed
- Git (optional, for version control)

### 2. Create Virtual Environment

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt
```

### 3. Configure Gemini API (Required for AI Assistant)

```powershell
# 3. Copy environment template
copy .env.example .env

# 4. Add your Gemini API key
# Edit .env file and add:
# GEMINI_API_KEY=your_actual_key_here
# GEMINI_MODEL=gemini-2.5-flash
# Optional: GEMINI_TEMPERATURE=0.2
# Optional: GEMINI_MAX_OUTPUT_TOKENS=1200
# Optional: AI_CONTEXT_ROW_LIMIT=40

# Never commit .env to version control — it's git-ignored
```

### 4. Initialize Database

```powershell
# 5. Initialize schema and load sample data
python scripts/init_db.py

# Or schema only (skip seeding):
python scripts/init_db.py --skip-seed

# To rebuild from scratch:
python scripts/init_db.py --reset --yes
```

### 5. Verify Database

```powershell
# 6. Full database verification report
python scripts/verify_db.py
```

### 6. Launch the Application

```powershell
# 7. Start Streamlit
streamlit run app.py
```

The app will open at `http://localhost:8501` in your default browser.

---

## 🔐 Gemini API Configuration

### Secure Configuration Methods

#### Method 1: `.env` File (Recommended for local development)

```dotenv
# .env file — git-ignored, never commit
GEMINI_API_KEY=your_actual_key_here
GEMINI_MODEL=gemini-2.5-flash
GEMINI_TEMPERATURE=0.2
GEMINI_MAX_OUTPUT_TOKENS=1200
AI_CONTEXT_ROW_LIMIT=40
```

**Important**: The `.env` file is listed in `.gitignore` and should never be committed to version control.

#### Method 2: Streamlit Secrets (For deployment)

Create `.streamlit/secrets.toml`:

```toml
# .streamlit/secrets.toml — do NOT commit to repo if it contains real keys
GEMINI_API_KEY = "your_key_here"
```

**Note**: Streamlit Cloud and other platforms provide built-in secrets management.

#### Method 3: System Environment Variable

```powershell
# Set in PowerShell
$env:GEMINI_API_KEY="your_key_here"

# Or in CMD
set GEMINI_API_KEY=your_key_here
```

### Gemini Key Validation

The app validates the key via `config.gemini_is_configured()` which checks:
- Key is not empty
- Key is not a placeholder (`your-key-here`, `your_api_key`, etc.)
- Key length >= 20 characters

If no valid key is found, the AI Assistant gracefully shows "Key not configured" and the rest of the app functions normally.

---

## ▶️ Running the Project

```powershell
# From the project root
streamlit run app.py
```

The application will start at `http://localhost:8501`.

### Initial Render

On first render:
- Database health diagnostics run
- Overview metrics load
- Sidebar navigation appears
- Filter options for the Artifact Catalog populate from data
- AI Assistant shows key status

### Subsequent Renders

- Session state persists module selection
- Filter selections remain across reruns (unless explicitly cleared)
- Module roadmap always displays all 8 planned modules

---

## 🗄️ Database Details

### SQLite Schema

Six related tables with primary keys, foreign keys, CHECK constraints, and a timestamp trigger:

| Table | Key Fields | Constraints |
|---|---|---|
| `artifacts` | `artifact_id` PK, `accession_number` UNIQUE | Category/condition whitelists, inspection interval 7–1095 days, non-negative values, 0/1 display flag |
| `conservation_records` | `record_id` PK, `artifact_id` FK | Status whitelist, cost ≥ 0, completion cannot precede scheduling |
| `exhibitions` | `exhibition_id` PK, `code` UNIQUE | Status whitelist, `end_date >= start_date` |
| `exhibition_artifacts` | `assignment_id` PK, two FKs | `UNIQUE(exhibition_id, artifact_id)`, positive display order |
| `visitors` | `visitor_id` PK, optional `exhibition_id` FK | Visitor/ticket/age whitelists, group size 1–500, rating 1–5, revenue ≥ 0 |
| `restoration_records` | `restoration_id` PK, two FKs | Status whitelist, follow-up flag 0/1, dates and cost checks |

### Relationship Policies

- `conservation_records` and `restoration_records` protect artifacts from deletion (`ON DELETE RESTRICT`)
- `exhibition_artifacts` assignments cascade when an exhibition is deleted
- Deleting an exhibition sets `visitors.exhibition_id` to `NULL` (keeps anonymised attendance data)
- `restoration_records.conservation_record_id` is optional; sets to `NULL` if treatment record removed

### Database Validation

`database.validate_database()` runs:
- `PRAGMA integrity_check`
- `PRAGMA foreign_key_check`
- Orphan scan
- Idempotence check
- Final validation report

### Sample Dataset

- **28 artifacts** across 10 categories and 5 condition levels
- **17 conservation records** with conservators, materials, and costs
- **6 exhibitions** spanning active, scheduled, draft, and completed programs
- **26 exhibition assignments** with scheduling overlaps and fragile objects
- **150 days of visitor history** with attendance, countries, ticket types, satisfaction, revenue
- **15 restoration records** with follow-up obligations (several intentionally overdue)

Dates are deterministic (fixed random seed) and refuse to duplicate on re-run.

---

## 🧪 Testing

### Test Suite

| Metric | Count |
|---|---|
| **Total tests** | **368** |
| **Passed** | **368** |
| **Failed** | **0** |
| **Skipped** | **0** |
| **Original Phase 5/6 tests** | **316** |
| **Phase 7 visitor intelligence tests** | **52** |

### Test Structure

| Test File | Tests | Purpose |
|---|---|---|
| `test_database.py` | Schema, FK, constraint, seeding tests | Verifies database integrity |
| `test_catalog.py` | Artifact search and filter tests | Verifies catalog functionality |
| `test_heritage_guard.py` | Risk assessment tests | Verifies risk scoring logic |
| `test_exhibition_readiness.py` | Eligibility scoring tests | Verifies exhibition readiness |
| `test_digital_restoration_timeline.py` | Restoration records tests | Verifies timeline and follow-ups |
| `test_visitor_intelligence.py` | **52 tests** | Visitor metrics, trends, demographics, CSV exports, edge cases |

### Running Tests

```powershell
pytest
```

All 368 tests run in approximately 2 minutes. Tests use `tmp_path` temporary databases only — the production database is never modified.

### Test Coverage Highlights

- Date-range filtering consistency (filtered ≤ unfiltered)
- CSV formula injection protection (all 4 prefixes neutralized)
- Empty database edge cases (metrics, trends, demographics, revenue)
- Weekly trends `strftime` format correctness
- Satisfaction calculation with date filters
- Revenue analytics with date filter parameter binding

---

## 📸 Screenshots

*(Placeholders — add actual screenshots after launching the app)*

| Feature | Screenshot |
|---|---|
| Dashboard Overview | ![Dashboard](screenshots/dashboard.png) |
| Artifact Catalog | ![Catalog](screenshots/catalog.png) |
| HeritageGuard Risk Scoring | ![HeritageGuard](screenshots/heritage_guard.png) |
| AI Heritage Assistant | ![AI Assistant](screenshots/ai_assistant.png) |
| Visitor Analytics | ![Visitor Analytics](screenshots/visitor.png) |

> Add these screenshots to a `docs/screenshots/` directory and reference them above.

---

## 🔮 Future Enhancements

- **Module 08**: Conservation Management — full CRUD for conservation treatments and costs
- **Module 09**: User Authentication and Authorization — role-based access control
- **Advanced AI**: RAG (Retrieval-Augmented Generation) with vector embeddings for semantic artifact search
- **Image Upload**: Pillow-based artifact image management with resizing and gallery display
- **Export Enhancements**: Excel export for analytics, PDF reports for exhibitions
- **API**: REST API endpoints for third-party integrations
- **Multi-user**: Concurrent user support with session management
- **Dark/Light Theme**: Toggle between heritage dark mode and light mode

---

## 👥 Author and Project Information

**Project**: HeritageVault — AI-Powered Heritage Preservation & Museum Intelligence Platform  
**Version**: 0.1.0  
**Primary Language**: Python 3.12  
**Framework**: Streamlit  
**Database**: SQLite with foreign-key enforcement  
**AI**: Google Gemini API (database-grounded, no RAG)  
**Design**: Navy/gold/beige color system, Cormorant Garamond / Inter fonts  

**Contact**: For technical evaluation or collaboration, please reach out via the GitHub repository.

**Repository**: [https://github.com/Vidhya1711/HeritageVault](https://github.com/Vidhya1711/HeritageVault)

---

## 📜 License

HeritageVault is licensed under the **MIT License**. See the `LICENSE` file for details.

---

## 🙏 Acknowledgments

- Google Gemini API for grounded AI assistance
- Streamlit for rapid Python web app development
- Plotly for interactive data visualization
- Pillow for image handling
- The museum and heritage preservation community for inspiration

---
# HeritageVault

**AI-Powered Heritage Preservation & Museum Intelligence Platform**

HeritageVault brings artifacts, conservation work, exhibitions, visitor analytics,
restoration history and an AI heritage assistant into a single, premium museum
dashboard. Built with Python, Streamlit, SQLite, Pandas, Plotly, Google Gemini
and Pillow.

> **Build status — Step 01: Foundation complete.**
> This step delivers the modular project structure, validated SQLite schema,
> foreign-key enforcement, realistic sample data, seeding/verification tooling,
> the museum design system and a live system-health landing page. The eight
> product modules are added in later reviewed steps.

---

## Quick start

```powershell
# 1. Create and activate a virtual environment (Windows PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your local environment file (never commit it)
copy .env.example .env

# 4. Create the schema and load sample museum records
python scripts/init_db.py

# 5. Verify tables, relationships and sample data
python scripts/verify_db.py

# 6. Launch the application
streamlit run app.py
```

On macOS/Linux use `source .venv/bin/activate` and `cp .env.example .env`.

Add your Gemini API key to `.env` when you work on the AI Heritage Assistant:

```dotenv
GEMINI_API_KEY=your-real-key
GEMINI_MODEL=gemini-2.5-flash
```

API keys are read from the environment only — nothing is hard-coded.

---

## Project structure

```text
HeritageVault/
├── app.py                              # Streamlit entry point (foundation shell)
├── config.py                           # Paths, Gemini settings, module registry
├── database.py                         # Connections, schema, validation, query helpers
├── seed_data.py                        # Realistic sample data + idempotent seeding
├── requirements.txt                    # Runtime dependencies
├── requirements-dev.txt                # Test dependencies
├── .env.example                        # Documented environment template
├── .gitignore                          # Excludes secrets, data and caches
├── README.md                           # Project documentation
├── data/
│   ├── heritagevault.db                # Local SQLite database (generated, git-ignored)
│   └── uploads/                        # Artifact imagery uploads (git-ignored)
├── heritagevault/
│   ├── __init__.py
│   ├── theme.py                        # Navy / gold / beige design system
│   ├── components.py                   # Reusable HTML UI primitives
│   └── services/
│       ├── __init__.py                 # Service-layer map for future modules
│       └── overview.py                 # Read-only landing-page analytics
├── scripts/
│   ├── init_db.py                      # CLI: initialize + seed the database
│   └── verify_db.py                    # CLI: full database verification report
└── tests/
    └── test_database.py                # Schema, FK, constraint and seeding tests
```

### What each file does

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit application shell. Shows live collection metrics, database health, restoration follow-ups and the module roadmap. Can initialize the database from the UI. |
| `config.py` | Single source of truth for app identity, database/upload paths, environment variables, Gemini settings and the planned module registry. Loads `.env` safely. |
| `database.py` | Owns the SQLite schema, opens connections with `PRAGMA foreign_keys = ON`, provides transaction-safe helpers, validates integrity and exposes small read helpers. |
| `seed_data.py` | Defines 28 artifacts, 17 conservation records, 6 exhibitions, 26 assignments, 150 days of visitors and 15 restoration records. Seeding is deterministic, transactional and runs once. |
| `heritagevault/theme.py` | Premium museum design system: deep navy background, antique gold accents, warm beige surfaces, Cormorant Garamond headings and Inter body text. |
| `heritagevault/components.py` | Reusable HTML building blocks (hero, metric cards, panels, chips, sidebar, roadmap, footer) so future pages stay consistent. |
| `heritagevault/services/overview.py` | Read-only queries for the landing snapshot. Future module services (catalog, HeritageGuard, conservation, exhibitions, visitors, restoration, assistant) follow the same pattern. |
| `scripts/init_db.py` | Safe CLI initialization: creates schema, seeds only when empty, supports `--skip-seed` and guarded `--reset --yes`. |
| `scripts/verify_db.py` | Proves the database is healthy: tables, FK pragma, integrity, orphan scans, coverage checks, idempotence and final validation. |
| `tests/test_database.py` | Pytest suite covering schema creation, FK enforcement, CHECK constraints, seeding, force reseed and reset. |

---

## Database design

Six related tables with primary keys, foreign keys, CHECK constraints, defaults,
indexes and a timestamp trigger:

```text
artifacts
  ├── 1:N ── conservation_records ── 1:N (optional) ── restoration_records
  ├── 1:N ── restoration_records
  └── N:M ── exhibitions  (through exhibition_artifacts)

exhibitions
  ├── 1:N ── exhibition_artifacts
  └── 1:N ── visitors (optional link; SET NULL on delete)
```

| Table | Key fields | Key constraints |
| --- | --- | --- |
| `artifacts` | `artifact_id` PK, `accession_number` UNIQUE | Category/condition whitelists, inspection interval 7–1095 days, non-negative values, 0/1 display flag |
| `conservation_records` | `record_id` PK, `artifact_id` FK | Status whitelist, cost ≥ 0, completion cannot precede scheduling |
| `exhibitions` | `exhibition_id` PK, `code` UNIQUE | Status whitelist, `end_date >= start_date` |
| `exhibition_artifacts` | `assignment_id` PK, two FKs | `UNIQUE(exhibition_id, artifact_id)`, positive display order |
| `visitors` | `visitor_id` PK, optional `exhibition_id` FK | Visitor/ticket/age whitelists, group size 1–500, rating 1–5, revenue ≥ 0 |
| `restoration_records` | `restoration_id` PK, two FKs | Status whitelist, follow-up flag 0/1, dates and cost checks |

Relationship policies:

- `conservation_records` and `restoration_records` protect artifacts from deletion
  (`ON DELETE RESTRICT`) — museum history is never silently destroyed.
- `exhibition_artifacts` assignments cascade when an exhibition is deleted.
- Deleting an exhibition sets `visitors.exhibition_id` to `NULL` while keeping
  anonymised attendance data.
- `restoration_records.conservation_record_id` is optional and set to `NULL` if a
  treatment record is removed.

Foreign keys are enabled per connection because SQLite disables them by default.
`database.validate_database()` also runs `PRAGMA integrity_check` and
`PRAGMA foreign_key_check`.

### Sample dataset

- **28 artifacts** across 10 categories (sculpture, painting, manuscript, textile,
  ceramics, metalwork, jewelry, photograph, furniture, archaeology) and all five
  condition levels (including several critical objects).
- **17 conservation records** covering planned, in-progress, on-hold and completed
  treatments with conservators, materials and costs.
- **6 exhibitions** spanning active, scheduled, draft and completed programmes.
- **26 exhibition assignments** including deliberate scheduling overlaps and
  fragile objects that will exercise Exhibition Readiness Intelligence.
- **150 days of visitor history** with attendance, countries, ticket types,
  satisfaction ratings and revenue.
- **15 restoration records** with follow-up obligations, several intentionally
  overdue for HeritageGuard risk scoring.

Dates in the sample data are generated relative to the day you seed, so overdue
inspections and follow-ups stay meaningful over time. Seeding is deterministic
(fixed random seed) and refuses to duplicate data on a second run.

---

## Commands

```powershell
python scripts/init_db.py                 # schema + seed if empty (safe to rerun)
python scripts/init_db.py --skip-seed     # schema only
python scripts/init_db.py --reset --yes   # rebuild database from scratch
python scripts/verify_db.py               # full verification report
python -m pytest                          # run the test suite
streamlit run app.py                      # launch the app
```

`--reset` without `--yes` aborts when sample data already exists.

---

## Configuration

Environment variables (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | — | Gemini API key for the AI Heritage Assistant |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Model used for grounded answers |
| `GEMINI_TEMPERATURE` | `0.2` | Low creativity to reduce drift |
| `GEMINI_MAX_OUTPUT_TOKENS` | `1200` | Response length cap |
| `AI_CONTEXT_ROW_LIMIT` | `40` | Maximum retrieved rows per assistant request |
| `HERITAGEVAULT_DATA_DIR` | `./data` | Runtime data directory |
| `HERITAGEVAULT_DB_PATH` | `./data/heritagevault.db` | Database file override |
| `HERITAGEVAULT_UPLOAD_DIR` | `./data/uploads` | Uploaded artifact images |

The app runs without a Gemini key; only the assistant step will require one.

---

## Roadmap

| Step | Module | Status |
| --- | --- | --- |
| 01 | Foundation: structure, database, seed data, theme, verification | ✅ Complete |
| 02 | Dashboard + Smart Artifact Catalog | ✅ Complete |
| 03 | HeritageGuard explainable risk intelligence | ✅ Complete |
| 04 | Conservation Management + Exhibition Intelligence | ✅ Complete |
| 05 | Visitor Analytics + Restoration Timeline | ✅ Complete |
| 06 | Gemini AI Heritage Assistant (strictly database-grounded) | ✅ Complete |
| 07 | Visitor Intelligence (Phase 7) | ✅ Complete |

---

## Troubleshooting

- **`sqlite3.OperationalError: database is locked`** — close any running
  Streamlit process before `--reset`, then retry.
- **Database already contains data** — seeding is intentionally idempotent. Use
  `--reset --yes` only when you want to discard the existing collection.
- **Missing Gemini key** — set `GEMINI_API_KEY` in `.env`; the rest of the app
  works normally.
- **Fonts look different offline** — the theme falls back to Georgia and the
  system UI font; layout and colours are unaffected.

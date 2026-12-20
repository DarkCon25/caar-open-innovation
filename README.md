# CAAR Open Innovation Architecture Platform

Academic Master 1 prototype for **Open Innovation Architecture for a National Insurance Company — CAAR (Algeria)**. It demonstrates an ecosystem model and API Gateway using simulated partners and a simulated legacy insurance Core. It does **not** connect to CAAR or use production data. The project is not legal certification.

## Objectives and features

- Model CAAR as the Keystone with six illustrative Niche Players and five strategic resources.
- Describe the four Task 2 innovation flows and the quote contract `POST /quotes/auto` v1.0.0.
- Demonstrate OAuth2-style client credentials, signed JWTs, scopes, partner quotas, validation, DTO transformation, Core Adapter, timeout and circuit breaker.
- Simulate damage assessment, telematics, garage claim acknowledgement, personal-data disclosure checks, processing register/logbook, consent, DPIA, transfer review, retention and breach workflows.
- Show measured in-process monitoring and generate actual local HTTP traffic reports in JSON/CSV.
- Render pages with Python, FastAPI, HTML/CSS and Jinja2.

## Architecture

```text
External digital partners → API Gateway → authentication/scopes → quota/validation
  → request transformation → Core Adapter (timeout/circuit breaker) → Simulated Legacy Core
                              ↘ SQLite security/compliance records
                              ↘ monitoring and structured logs
Jinja2 web dashboard reads ecosystem/flow data and local runtime measurements
```

The Gateway is the only partner-facing quote route to the simulated Core. Read the [technical architecture](docs/technical_architecture.md) and [six diagrams](docs/architecture_diagrams.md).

## Technology

Python 3.11+ (developed/tested with Python 3.14), FastAPI, Pydantic Settings, SQLAlchemy, SQLite, Jinja2, Uvicorn, pytest and HTTPX (development traffic simulator). There is no JavaScript application framework. `requirements.txt` contains runtime dependencies; `requirements-dev.txt` adds tests and simulator dependencies.

## Project map

```text
app/api/          JSON API routers, OAuth2/JWT dependencies, monitoring and compliance
app/core/         environment settings and logging
app/database/     SQLAlchemy tables, SQLite engine and additive schema initialization
app/legacy/       Core Adapter and simulated Core
app/schemas/      Pydantic request/response contracts
app/services/     ecosystem, flows, Gateway, privacy and monitoring rules
app/templates/    Jinja2 pages
app/static/css/   responsive styles
app/web/          server-rendered page routes
scripts/          local secret initializer and HTTP traffic simulator
tests/            ecosystem, API, Gateway, security, privacy, monitoring tests
sample_requests/  sample API requests
data/reports/     generated JSON/CSV simulation outputs
docs/             phase documents and final handover package
```

## Windows setup and run

Open PowerShell and enter the project directory:

```powershell
Set-Location 'D:\Study\ecosystem\mini-project'
py -3.11 --version
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python scripts\initialize_gateway_secrets.py
```

The virtual environment isolates project packages. PowerShell activation only changes the current terminal; activate it again in a new terminal. If PowerShell blocks the activation script, use the environment's interpreter directly: `\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` and `\.venv\Scripts\python.exe -m uvicorn app.main:app --reload`.

The initializer creates local random demo partner secrets, JWT signing secret and admin token if blank. It prints no secret values. Keep `.env` private and out of deliverables. No real account or CAAR credentials are supplied. For a demo, read the configured client IDs from `.env` (defaults are `ouedkniss-demo`, `banks-demo`, `garage-network-demo`, `telematics-provider-demo`, and `insurtech-demo`); client secrets must stay local.

Start the application:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open <http://127.0.0.1:8000/> for the website, <http://127.0.0.1:8000/docs> for Swagger UI, <http://127.0.0.1:8000/openapi.json> for OpenAPI, <http://127.0.0.1:8000/gateway> for the API Testing Console, and <http://127.0.0.1:8000/security> for the local security/compliance dashboard. Database tables and synthetic register examples initialize at app startup.

## Automated tests and traffic simulation

With the project environment active:

```powershell
python -m pytest -q
python -m compileall -q app scripts tests
```

Start the application in another terminal before HTTP simulation. Example short run:

```powershell
python -m scripts.simulate_traffic --count 20 --workers 8 --duration 5
```

Run 10,000 quote requests targeted over one minute:

```powershell
python -m scripts.simulate_traffic --count 10000 --workers 128 --duration 60 --partner ouedkniss --distribution valid
```

Failure, invalid and mixed examples:

```powershell
python -m scripts.simulate_traffic --count 30 --workers 10 --duration 5 --failure unavailable
python -m scripts.simulate_traffic --count 100 --workers 16 --duration 10 --distribution mixed --invalid-percent 20
```

The CLI needs a private admin token for protected baseline metrics. The scenario restores Core mode to `available` after its run. Reports are written to `data/reports/`; export/copy those JSON and CSV files as artifacts. The traffic simulator sends actual local HTTP requests, but they are not external users. The separate `/api/gateway/demo/traffic` endpoint makes 10,000 bounded in-process quota attempts and is not a network stress test.

## API and demonstrations

- Public partner calls: `POST /oauth/token`, `POST /quotes/auto`, `POST /api/integrations/damage-assessments`, `POST /api/integrations/telematics`, `POST /api/garages/claim-declarations`.
- Read-only mapping calls: `/api/ecosystem/*`, `/api/flows*`, `/health`.
- Admin APIs require `X-Security-Admin-Token`; internal monitoring and simulation routes are under `/internal/*`.
- API endpoints, auth, schema and status behavior: [API reference](docs/api_reference.md).
- Step-by-step professor walkthrough: [academic demonstration plan](docs/academic_demonstration_plan.md).

## Requirements traceability and learning material

- [Professor requirements traceability matrix](docs/professor_requirements_traceability.md)
- [Learning guide](LEARNING_GUIDE.md)
- [Final audit](docs/final_project_audit.md)
- [Complete final project tree](docs/final_project_tree.md)
- [Testing and performance report](docs/testing_performance_report.md)
- [Windows setup and execution guide](docs/windows_run_guide.md)
- [Security and legal discussion](docs/phase5-security-compliance.md)
- [Phase 0–6 records](docs/phase0_analysis.md), [`phase2_ecosystem.md`](docs/phase2_ecosystem.md), [`phase3_open_innovation_flows.md`](docs/phase3_open_innovation_flows.md), [`phase4_gateway.md`](docs/phase4_gateway.md), [`phase6_monitoring_performance.md`](docs/phase6_monitoring_performance.md)
- Updated Word academic report with implementation-aligned diagrams: [CAAR_Open_Innovation_Architecture_PHASE7_HANDOVER.docx](CAAR_Open_Innovation_Architecture_PHASE7_HANDOVER.docx). The existing [PDF report](CAAR_Open_Innovation_Architecture_FINAL.pdf) has the same updated figures and implementation notes. The earlier Word report copies are retained unchanged because they may be open in Word; use the Phase 7 handover DOCX as the current editable report.

## Database, reports and limitations

Default SQLite file: `data/caar_open_innovation.db`. Startup uses SQLAlchemy `create_all` plus additive SQLite column updates. The six partner directory entries and credentials are seeded idempotently; startup does not reset partner states or business records. Successful quote and garage operations are stored in `quote_records`, `garage_order_records`, and the processing log, with metadata-only audit events. There is no destructive reset endpoint; the normal startup initializer is the safe synthetic-data initialization path. No versioned migration framework is present; back up an existing database before schema updates. Synthetic local reports are in `data/reports/`; retain them for academic evidence, and do not publish request artifacts if they contain non-synthetic information.

Rate limits, breaker state and live monitoring are in process memory and reset on restart. Multiple workers do not share that state. SQLite and the demo secret handling are not production infrastructure. The 10,000-request local run completed 10,000 responses but took an 84.60-second dispatch span (118.21 req/s); it did **not** achieve the 60-second target. See the report for actual counts, latencies and failure scenarios. The five-day notification period in Law 25-11 Article 45 bis 8 is scoped to that title's criminal-justice processing context; the prototype does not assert it as a general insurance deadline. The separate 72-hour setting is an internal target.

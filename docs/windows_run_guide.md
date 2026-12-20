# Windows Installation and Execution Guide

Tested project root: `D:\Study\ecosystem\mini-project`. Requires 64-bit Python 3.11 or newer and Windows PowerShell. SQLite ships with Python. The setup below uses a project-local virtual environment so its dependencies are reproducible and isolated.

## 1. Open the project

```powershell
Set-Location 'D:\Study\ecosystem\mini-project'
py -3.11 --version
```

`Set-Location` ensures commands and relative data paths start from the project root.

## 2–3. Create and activate the environment

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

The first command creates a private interpreter and packages folder in `.venv`. Activation puts that interpreter first in this PowerShell session. Repeat activation in each new terminal. If script policy prevents activation, run `.\.venv\Scripts\python.exe` explicitly for all later commands.

## 4. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` installs runtime packages plus pytest and HTTPX required by test/simulation tooling.

## 5. Configure environment

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python scripts\initialize_gateway_secrets.py
```

The initializer fills blank local keys and partner credentials with random values; it does not print them. `.env` is ignored by Git and must stay private. There are no shared/default passwords to disclose.

## 6. Initialize the database

No separate migration command exists. At application startup SQLAlchemy creates missing tables and adds a small set of backward-compatible SQLite columns. It also seeds four clearly synthetic processing-register rows. The default file is `data\caar_open_innovation.db`. Back up that file before running on any database that matters.

## 7. Start the app

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Uvicorn serves the ASGI app and reloads Python code during development. Keep this window open. `start.cmd` is also available, but the command above makes interpreter selection explicit.

## 8–9. Open the website and API docs

- Website: <http://127.0.0.1:8000/>
- Ecosystem: <http://127.0.0.1:8000/ecosystem>
- Innovation flows: <http://127.0.0.1:8000/flows>
- Local Gateway dashboard: <http://127.0.0.1:8000/gateway>
- Local security dashboard: <http://127.0.0.1:8000/security>
- Swagger UI: <http://127.0.0.1:8000/docs>
- OpenAPI JSON: <http://127.0.0.1:8000/openapi.json>
- Liveness: <http://127.0.0.1:8000/health>

Sensitive compliance/internal APIs require `X-Security-Admin-Token`; retrieve its value locally from `.env` without copying it into documentation or screenshots.

## 10. Run automated tests

In a second PowerShell terminal, change to the project root, activate `.venv`, then:

```powershell
python -m pytest -q
python -m compileall -q app scripts tests
```

Pytest executes the retained tests. `compileall` checks syntax and imports for compilation, but it does not replace runtime tests.

## 11–13. Run stress scenarios and export reports

With the app still running, use another activated terminal:

```powershell
python -m scripts.simulate_traffic --count 20 --workers 8 --duration 5
python -m scripts.simulate_traffic --count 10000 --workers 128 --duration 60 --partner ouedkniss --distribution valid
python -m scripts.simulate_traffic --count 100 --workers 16 --duration 10 --distribution mixed --invalid-percent 20
python -m scripts.simulate_traffic --count 30 --workers 10 --duration 5 --failure unavailable
```

Each command requests a simulated partner token and posts actual local HTTP quote requests. Failure simulation uses the admin token to change Core mode and restores `available` afterward. The required admin token must be present in `.env`. JSON and CSV reports are generated under `data\reports\`. Copy the desired report files to the submission package to export them. The 10,000/60 scenario may take longer than 60 seconds; record the generated result rather than claiming the target was met.

## Database and migrations limitation

This project has no Alembic migration files or command. Startup's `create_all` plus additive column checks are the actual schema setup. Do not run a guessed `alembic upgrade` command. For a clean test database, set `DATABASE_URL=sqlite:///./data/phase7_clean.db` before starting a new Python process, then remove that disposable database after confirming it is the intended generated file.

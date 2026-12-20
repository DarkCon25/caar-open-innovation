# Technical Architecture

## Scope

This Python-centered modular monolith is an academic simulation of an open-innovation architecture for the CAAR Algeria case study. FastAPI exposes JSON APIs and server-rendered Jinja2 pages in one ASGI application. SQLite/SQLAlchemy store compliance and credential lifecycle records. Nothing connects to CAAR production systems.

## Request path

```text
Partner → OAuth2 client credentials → Gateway JWT → scope → quota → Pydantic request validation
        → external-to-internal DTO mapping → Core Adapter → Simulated Legacy Core
        → normalized response → partner
```

`app/main.py` constructs the app, initializes the SQLAlchemy schema and register seed at startup, attaches routers, and records request status/latency and a correlation ID. `app/api/` contains HTTP contracts and dependencies. `app/services/` contains ecosystem, flow, Gateway, privacy and monitoring rules. `app/legacy/adapter.py` is the only quote-path boundary to `SimulatedLegacyCore`.

## Modules and responsibilities

- `app/core/config.py`: typed environment settings, `.env` loading and project-root resolution.
- `app/core/logging_config.py`: console logging configuration.
- `app/database/models.py`, `database.py`: SQLAlchemy metadata, SQLite engine/session scope, `create_all`, and carefully additive schema updates. There is no Alembic or versioned migration history.
- `app/schemas/`: Pydantic API contracts, including aliases that preserve professor-specified camelCase.
- `app/services/ecosystem.py`, `flow_matrix.py`: CAAR Keystone, six illustrative Niche Players, resources and four Task 2 rows.
- `app/services/gateway.py`, `app/api/security.py`: simulated partner registry, credential verification, JWT issuance/checking, scope dependency, quotas and bounded security events.
- `app/services/transformation.py`: public QuoteRequest to internal Core DTO and result back to public QuoteResponse.
- `app/legacy/adapter.py`: concurrency cap, request timeout, Core metrics and closed/open/half-open circuit breaker. It does not retry quote creation.
- `app/legacy/simulated_core.py`: deterministic illustrative calculation, not a legacy system connector.
- `app/services/privacy.py`, `app/api/compliance.py`: synthetic processing register/logbook, consent, minimization, disclosure checks, DPIA, transfer, breach and retention workflows. Sensitive API views/mutations require the configured admin token; partner disclosure checks require authenticated scoped callers.
- `app/services/monitoring.py`, `app/api/monitoring.py`: bounded process-local metric summaries and admin-only operational endpoints.
- `app/web/routes.py`, `app/templates/`, `app/static/css/app.css`: Jinja2 pages and responsive CSS. Gateway and security dashboards are restricted to loopback clients.
- `scripts/simulate_traffic.py`: real local HTTP client requests, run report generation, optional controlled Core failure modes.

## Authentication and boundaries

`POST /oauth/token` implements a local client-credentials simulation. It returns a signed, short-lived HS256-format JWT. The application checks signature, issuer, expiry, partner status/version and scopes on calls. The token endpoint is not a standards-certified authorization server. Secret rotation is modeled for partner credentials; JWT signing-key rotation and refresh tokens are not implemented. The admin token is a separate header-based control for academic admin routes.

`quote:write`, `claim:write`, `telematics:write` and `damage:read` are checked independently from identity. Partner quotas use a process-local sliding time window. A 429 includes `Retry-After`. Validation errors on `/quotes/auto` use 400 to match the professor's contract; other FastAPI validation errors default to 422.

## Data flow and privacy

Quote input keeps the workshop's driver fields for contract fidelity. Data is transformed into a Core-only DTO; the public response does not return driver details. The separate disclosure demonstration requires an authenticated digital-platform/bank quote partner, partner identity match, configured purpose, recognized basis label, and matching active consent when the basis is `consent`; it returns a minimized age band and selected vehicle attributes and records metadata. The other accepted basis labels only pass a workflow check: the prototype cannot adjudicate legal applicability.

Processing logs omit request bodies. Consent subjects are represented by a SHA-256 reference hash. This is pseudonymization for the example, not anonymization or a production privacy guarantee. SQLite is not encrypted by this application.

## Failure handling and monitoring

Core work is bounded by a semaphore and timeout. Consecutive failures open the circuit; after the recovery interval one probe is admitted. A failed probe reopens the breaker; a successful probe closes it. 429 is quota rejection; 503 means Core timeout, overload, unavailability or open breaker. HTTP/Core samples and event counters are bounded and process-local; local JSON/CSV simulator artifacts are durable files under `data/reports/`.

## Security and legal scope

Risks and workflows are documented in [`phase5-security-compliance.md`](phase5-security-compliance.md). Law 25-11 Article 45 bis 8's five-day notice appears within the title for criminal-justice-purpose processing, not as a general insurance incident deadline. The 72-hour value is only an internal target. The code is not legal advice, formal compliance, DPIA, or certification.

## Diagrams

All six consolidated implementation-aligned diagrams are in [`architecture_diagrams.md`](architecture_diagrams.md). Historical phase diagrams remain as historical explanations; this document and the consolidated diagrams describe current code paths and explicit simulation limits.

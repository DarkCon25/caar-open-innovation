# Learning Guide

This guide explains the main project ideas rather than every source line. Every partner, customer, quote, price and legacy system in this project is illustrative.

## Folders

- `app/api/`: FastAPI route handlers. They translate HTTP requests into validated data and call services.
- `app/schemas/`: Pydantic data models. These define required JSON fields and public names.
- `app/services/`: Python rules and orchestration, separated from HTTP response formatting.
- `app/legacy/`: adapter boundary and simulated Core.
- `app/database/`: SQLAlchemy tables, engine and request session helper.
- `app/core/`: settings and logging.
- `app/web/`, `app/templates/`, `app/static/`: Jinja2 route context, HTML templates, and CSS.
- `tests/`: executable checks of API and domain behavior.
- `scripts/`: credential initialization and local HTTP traffic simulation.
- `docs/`: architecture, API, legal notes, test results and presentation evidence.

## How a FastAPI request travels

1. Uvicorn accepts HTTP and passes it to the ASGI app in `app/main.py`.
2. Middleware assigns a correlation ID and starts a timer.
3. FastAPI finds the route by method and path.
4. Pydantic validates the JSON body and converts it into a typed model.
5. Dependencies enforce authentication, scope and quota before the handler runs.
6. The handler calls a service/adapter and returns a JSON response or an HTTP error.
7. Middleware adds the correlation ID response header and records status/latency.

## OAuth2-style client credentials and JWT

A machine partner sends `client_id` and `client_secret` to `POST /oauth/token` as form data. The simulation verifies the secret, then signs a short-lived token that identifies the partner and includes allowed scopes. On a protected endpoint, the Gateway validates the signature/issuer/expiry and checks that the partner has the specific permission. A token is proof of identity within this demo; a scope is the allowed action. A real deployment should use a proper authorization server and managed signing keys.

## Scope and rate limiting

`require_quote_partner`, `require_claim_partner` and similar dependencies make the endpoint's needed action explicit. After a valid token and scope, the Gateway keeps timestamps in a per-partner process-local queue. Old timestamps age out of the configured window. When the quota is full, the Gateway responds with 429 and `Retry-After` without calling the Core. State resets on restart and is not shared across multiple app workers.

## Validation and transformation

The external quote contract uses professor-specified camelCase JSON such as `registrationYear`. Pydantic aliases preserve that spelling. `app/services/transformation.py` maps it to an internal snake_case Core DTO. The Core can change without changing the partner-facing contract. The result is then mapped back to `quoteId`, `annualPremium`, `currency`, `validUntil`, and `subscriptionUrl`.

## Core Adapter and simulated Core

The quote route calls `CoreAdapter.create_quote`, not the Core directly. The adapter limits concurrent calls, enforces a timeout and manages the circuit breaker. If repeated failures exceed the threshold, the breaker opens and quickly rejects calls with 503. After the recovery interval, one request acts as a half-open probe. Success closes the breaker; failure opens it again. There are no automatic retries because quote creation could have side effects in a real system. `SimulatedLegacyCore` only calculates a deterministic example price.

## Personal data and privacy controls

Quote requests keep the dates required by the workshop contract. The public response does not echo personal input. The separate disclosure check requires an authenticated quote partner, matching partner identity, a recognized basis label and a registered purpose. For consent, it additionally checks the subject hash, purpose, partner and withdrawal state. The response gives an age band plus selected vehicle fields, not the submitted identity. It records operation metadata without body fields. A recognized basis label is not proof that the legal basis applies; that needs an organization/legal assessment.

SQLite records synthetic register, logbook, credential lifecycle, consent, DPIA, transfer and breach workflows. Admin endpoints require a separate `X-Security-Admin-Token`. The database itself is not encrypted by this prototype.

## Monitoring

`app/services/monitoring.py` keeps bounded lists/counters for HTTP statuses, latency percentiles, partner groups and Core outcomes. `/gateway` displays measurements from current process memory. `/internal/metrics` exposes protected structured data. These are not durable metrics; they reset on app restart.

## Traffic simulator

`python -m scripts.simulate_traffic` calls the running local `/oauth/token` endpoint, then uses an HTTPX client and worker pool to post requests. It can pace a target rate and create valid, invalid or mixed bodies. Each response becomes a JSON record and CSV row. A report measures sent responses, status counts, latencies, offer rate and Core forwarded count. The 10,000 request run completed but did not meet its 60-second target; see [`testing_performance_report.md`](docs/testing_performance_report.md).

## Tests

Run `python -m pytest -q` at the project root. Test files cover ecosystem definitions, flow contracts, Gateway token/scope/quota behavior, database-backed privacy workflows, monitoring endpoints and circuit-breaker behavior. A successful test suite means those coded expectations passed in the local test environment; it does not certify production readiness or legal compliance. `python -m compileall -q app scripts tests` checks syntax compilation, not behavior.

## Flows to explain aloud

### Quote

1. Partner gets JWT using client credentials.
2. Partner posts QuoteRequest with bearer token.
3. Gateway validates token, `quote:write`, quota and body.
4. Transformer maps public fields to internal Core names.
5. Adapter calls simulated Core with a timeout.
6. Transformer returns a public DZD QuoteResponse.

### Unauthorized call

1. Missing/invalid JWT stops at authentication (401).
2. Valid JWT without required scope stops at authorization (403).
3. Over-quota partner stops before Core (429 + Retry-After).

### Core outage

1. Adapter call times out or Core is unavailable.
2. Failure count advances and Gateway returns 503.
3. Open breaker rejects repeated calls without forwarding.
4. One half-open probe is allowed after recovery delay.

### Data disclosure

1. Authenticated quote partner submits a purpose-bound request.
2. Gateway checks caller identity, processing activity, recognized basis, and matching active consent if consent was selected.
3. Data service returns only minimized values and saves metadata, not the request body.

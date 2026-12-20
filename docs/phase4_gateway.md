# Phase 4 — API Gateway (academic simulation)

## Scope and integration

The app is an academic simulation only. It has no connection to CAAR production systems and does not represent real partner registrations. The Phase 2 partner identities and Phase 3 request/response models and integration services are reused. QuoteRequest and QuoteResponse remain the public contract. OAuth2/JWT, per-partner quotas, security event monitoring, the Core Adapter and the simulated Legacy Core are new. Existing Phase 3 integration endpoints now require their declared scope.

## Architecture

```mermaid
flowchart LR
  P[Digital partner] -->|OAuth2 client credentials| G[FastAPI API Gateway]
  P -->|Bearer JWT + JSON| G
  G --> A[Authentication: JWT signature, issuer, expiry]
  A --> S[Scope authorization]
  S --> Q[Per-partner sliding-window quota]
  Q --> V[Phase 3 Pydantic validation]
  V --> T[External-to-Core transformation]
  T --> CA[Core Adapter: timeout and circuit breaker]
  CA --> LC[Simulated Legacy Core]
  G --> D[Jinja2 monitoring dashboard]
  G --> L[Structured logs and bounded event history]
```

The simulated partner registry is configured in `app/services/gateway.py` using client IDs, secret values from `.env`, scopes and per-minute limits from environment-backed settings. Startup script generates local random credentials without displaying them. This is a seeded academic registry, not a public registration service.

## OAuth2 / JWT

`POST /oauth/token` accepts form-encoded `grant_type=client_credentials`, `client_id`, and `client_secret`. A valid seeded client receives a signed HS256 JWT with `sub`, `scope`, `iat`, `exp`, and `iss`. The secret is not in source files. JWT signing uses `CAAR_GATEWAY_SIGNING_SECRET`; partner secrets and the signing key are held in the ignored local `.env`. Partner secret comparison uses PBKDF2-HMAC-SHA256 and constant-time comparison. The API validates the signing algorithm, HMAC, issuer, timestamps, partner identity and granted scopes on each call.

This is not a production authorization server: the client registry is local configuration, token signing key rotation and revocation are not implemented, and the in-process event store is volatile. Partner credential verifiers are keyed SHA-256 digests; generated client secrets have 192 bits of randomness. Production should use a vetted identity provider, key rotation, secret vault, audited revocation, TLS and external persistent audit storage.

| Simulated partner | Partner ID | Scope | Default quota |
|---|---|---|---:|
| Ouedkniss | `digital-platforms` | `quote:write` | 60/min |
| Bank partner | `banks` | `quote:write` | 30/min |
| Garage network | `garages` | `claim:write` | 30/min |
| Telematics provider | `car-makers` | `telematics:write` | 120/min |
| InsurTech provider | `insurtech-startups` | `damage:read` | 60/min |

Scopes are checked separately from identity. Missing/invalid/expired tokens return 401; valid tokens without endpoint permission return 403. The in-memory sliding window is per partner and includes `Retry-After` on 429. It is suitable for one local academic process only: concurrent Gateway instances do not share quota state.

## Quote processing and Core boundary

The supported quote operation is `POST /quotes/auto`, API v1.0.0, scope `quote:write`. Phase 3 `QuoteRequest` aliases and validation are preserved. `transformation.py` maps the external camelCase contract to an internal snake_case Core DTO, then maps the Core result back to the established `quoteId`, `annualPremium`, `currency`, `validUntil`, and `subscriptionUrl` response. Invalid input keeps the project’s established 400 response.

`CoreAdapter` is the only Gateway route to `SimulatedLegacyCore`. The Core simulation receives the driver, vehicle and coverage, generates a quote and illustrative premium, and is not a real CAAR Legacy Core. A configured timeout bounds the wait. There are no automatic retries for quote creation because it is a non-idempotent operation. Consecutive Core errors open a circuit breaker; after its recovery interval one request is admitted in half-open state. Core timeout/unavailability/open breaker returns 503. HTTP 429 means the *partner* exceeded its quota; HTTP 503 means the *Core path* cannot currently complete the request.

### Request sequence

```mermaid
sequenceDiagram
  participant Partner
  participant Gateway
  participant Adapter as Core Adapter
  participant Core as Simulated Legacy Core
  Partner->>Gateway: POST /oauth/token (client credentials)
  Gateway-->>Partner: access_token (JWT, scope, expiry)
  Partner->>Gateway: POST /quotes/auto (Bearer JWT + JSON)
  Gateway->>Gateway: Validate JWT, scope, quota and QuoteRequest
  Gateway->>Adapter: Transformed internal quote DTO + correlation ID
  Adapter->>Core: Quote request (bounded timeout)
  Core-->>Adapter: Quote result
  Adapter-->>Gateway: Normalized result
  Gateway-->>Partner: 200 QuoteResponse JSON
  Note over Gateway: Invalid token 401; missing scope 403; malformed body 400
  Note over Gateway: Quota exceeded 429 + Retry-After; Core failure 503
```

The professor's Slide 9 labels the quote call `GET /quotes/auto`, while Slides 7 and 8 specify `POST` and a JSON body. This implementation retains `POST` because quote creation submits a structured request body; it does not introduce a second conflicting endpoint.

## Rate-limit scenario: Ouedkniss 10,000 requests

With the default 60/minute policy, `POST /api/gateway/demo/traffic` invokes the same sliding-window quota function with an isolated, short-lived bucket for the Ouedkniss simulation. It forwards only admitted attempts through the same Core Adapter; rejected attempts are counted as quota violations. The demonstration cannot reset or consume the partner's live request window. The JSON response reports attempts, admitted, HTTP-429-equivalent rejected and forwarded counts. This is a bounded in-process scenario, not 10,000 external HTTP clients. The endpoint is restricted to the Ouedkniss client.

## Observability and dashboard

Every HTTP response includes `X-Correlation-ID` (or echoes a supplied value). JSON logs record request ID, partner ID when authenticated, method, path, status and duration. Authentication, authorization, quota and Core events are recorded without access tokens, secrets or request bodies. The adapter receives the request correlation ID. `/gateway` is available to localhost clients; `/api/gateway/status` and `/api/gateway/partners` require the configured security admin token. These expose live process values, not durable audit history; restart clears them.

## Run and verify on Windows PowerShell

From `D:\Study\ecosystem\mini-project`:

```powershell
$env:PYTHONPATH = "D:\software\caar-python-packages"
python scripts\initialize_gateway_secrets.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The secret initializer preserves existing values and never prints secrets. Keep `.env` private. Open `http://127.0.0.1:8000/gateway` and `/docs`. Run tests in another PowerShell window:

```powershell
$env:PYTHONPATH = "D:\software\caar-python-packages"
python -m pytest -q
```

For a controlled Core failure, stop the server and restart with `CAAR_SIMULATED_CORE_MODE=unavailable` in `.env`; restore `available` to resume. Timeout and circuit settings are configurable in `.env`.

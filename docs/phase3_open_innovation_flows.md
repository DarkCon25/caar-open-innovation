# Phase 3 — Open Innovation Flow Matrix

This phase established the four CAAR flows from workshop Slide 6 and the automobile quote interface from Slides 7–8. Phase 4 now applies the Gateway controls described in this historical Phase 3 baseline. All partner services, quotes, assessments, telematics records and garage responses remain simulated. No CAAR production service, real customer data, AI vendor or partner endpoint is contacted.

## Workshop principles (Slide 5)

- **Rules, not content:** CAAR's API Gateway defines access rules; it does not own the partner's specialist contribution.
- **Fair access:** partner identity, scopes and quotas are enforced by the academic Gateway simulation. Equal process does not imply equal permissions.
- **Inbound and outbound:** inbound flows absorb external knowledge/data into CAAR; outbound flows expose selected CAAR services to partners.
- External partners go through the Gateway. The simulated Legacy Insurance Core is an internal service and has no partner-facing route.

## The four Slide 6 flows

| Direction | Initiative | Partner | Value for CAAR | Value for partner | Format |
|---|---|---|---|---|---|
| Inbound / upstream | Photo-based damage recognition API | InsurTech Startup | Assessment target under two hours rather than five days (workshop scenario) | Claims volume and reference-customer opportunity | REST/JSON |
| Inbound / upstream | Telematics data feed | Car Maker / Telematics Provider | Behavior-based pricing and improved risk assessment | Data monetization | MQTT or asynchronous REST |
| Outbound / downstream | Instant quote API | Ouedkniss / Banks | Qualified prospect acquisition | Additional service and potential commission | REST/JSON |
| Outbound / downstream | Claim declaration API | Garage Network | Less call-center congestion | Simplified workflow and faster payment | REST with webhooks |

The flow matrix is assembled in Python by resolving partner IDs against the Phase 2 ecosystem registry. The website does not keep a second set of participant entities.

### Flow 1 — Photo-based damage recognition

CAAR sends a claim reference, damage-photograph references and relevant claim information through the Gateway to the simulated InsurTech adapter. The adapter returns a damage assessment, estimated-damage information and result status. Its Python implementation creates a deterministic illustrative result; it does not transmit or process image bytes and is not a real AI provider. The workshop's under-two-hour versus five-day statement is a target scenario, not a measured prototype result.

### Flow 2 — Telematics data feed

The simulated Car Maker / Telematics Provider sends a vehicle identifier, driving indicators, usage information and mileage. The asynchronous Python endpoint validates the record and returns its structured accepted form with HTTP 202. This models MQTT/asynchronous REST delivery without a broker or background queue. CAAR can use such information for behavior-based pricing and risk assessment; a partner may monetize its data service.

### Flow 3 — Instant quote API

An approved Ouedkniss or bank partner requests an automobile quote through the simulated Gateway. The internal simulated Core calculates an illustrative 45,000.00 DZD premium. CAAR gains a qualified prospect; the digital partner gains an additional service and a potential commission opportunity. The example is not an actual CAAR price, binding quote or offer.

### Flow 4 — Claim declaration for Garage Network

CAAR sends a simulated claim declaration and repair-order reference through the Gateway to the Garage Network adapter. The response acknowledges receipt and gives the next workflow step. REST is suitable for the initial declaration; webhooks can later report asynchronous repair-status changes. The current prototype documents that extension but does not deliver real webhooks or order repairs.

## Quote API contract (Slide 7)

- **Method and path:** `POST /quotes/auto`
- **Version:** `v1.0.0` (`X-API-Version` response header and OpenAPI extension)
- **Format:** REST/JSON
- **Authentication contract:** OAuth2 scope `quote:write`
- **QuoteRequest:** required `coverage` (`TIERS` or `TOUS_RISQUES`), `vehicle` object (`registrationYear`, `brand`, `model`, `fiscalPower`), and `driver` object (`birthDate`, `licenseDate`, `wilaya`). Dates are validated as ISO calendar dates. External names remain camelCase exactly as shown in Slide 7.
- **QuoteResponse:** `quoteId` (UUID), `annualPremium` (number), `currency` (`DZD`), `validUntil` (date-time), and `subscriptionUrl` (URI). The response contains only these five fields; `X-Prototype-Result: simulated` marks the response as illustrative.
- **Status contract:** 200 successful quote; 400 invalid request; 401 missing/invalid token; 403 insufficient `quote:write` scope; 429 quota exceeded with a `Retry-After` header.

Pydantic models validate the JSON contract. FastAPI exposes the request/response models and OAuth2 client-credentials scheme in Swagger UI. The initial Phase 3 milestone did not enforce JWT or quotas; Phase 4 adds JWT validation, scope authorization, partner-specific quotas, request transformation, and Core Adapter forwarding. Invalid quote bodies return HTTP 400 in this prototype to match the workshop contract.

## Quote request sequence (Slide 8)

```mermaid
sequenceDiagram
    participant P as Approved Partner
    participant G as API Gateway
    participant C as Simulated Legacy Insurance Core
    P->>G: POST /quotes/auto + Bearer token (quote:write) + JSON
    G->>G: OAuth2/JWT check and rate-limit/quota check
    alt Quota exceeded
        G-->>P: HTTP 429 Too Many Requests + Retry-After
    else Quota OK
        G->>G: Validate QuoteRequest; transform if required
        G->>C: Forward authorized quote request
        C->>C: Calculate illustrative premium
        C-->>G: Pricing result (45,000.00 DZD)
        G-->>P: HTTP 200 + QuoteResponse JSON
    end
```

1. The approved partner submits the JSON body and bearer token to the Gateway.
2. The Gateway authenticates the OAuth2/JWT token and checks the `quote:write` scope.
3. It checks rate limits and quotas. If exceeded, it returns HTTP 429 and `Retry-After` without calling the Core.
4. Otherwise, it validates the request and applies any required transformation.
5. It forwards the request to the internal simulated Legacy Insurance Core, which calculates the illustrative premium.
6. The result returns through the Gateway to the partner as HTTP 200 `QuoteResponse` JSON.

This historical sequence is now implemented by the Phase 4 Gateway, with a dedicated Core Adapter and simulated Legacy Core. See `phase4_gateway.md` for component and failure paths.

## Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /flows` | Server-rendered Open Innovation Flow Matrix page |
| `GET /api/flows` | JSON representation of the four flows |
| `GET /api/flows/{flow_id}` | One flow's data and values |
| `POST /api/integrations/damage-assessments` | Simulate the inbound InsurTech assessment |
| `POST /api/integrations/telematics` | Asynchronously accept simulated inbound telematics |
| `POST /quotes/auto` | Slide 7 quote contract and simulated quote result |
| `POST /api/garages/claim-declarations` | Simulate CAAR's outbound garage declaration |

Swagger UI at `/docs` provides executable partner integrations. The quote and integration routes require their respective OAuth2 scopes and enforce partner quotas.

## Verification against the professor's material

| Professor requirement | Implementation | File/module | Test result |
|---|---|---|---|
| Slide 5: rules, fair access, inbound/outbound distinction | Existing governance page retained; Flow Matrix separates directions and marks Gateway controls | `app/services/ecosystem.py`, `app/templates/flow_matrix.html` | Checked by Phase 2 tests and Phase 3 suite |
| Slide 6: four partners, initiatives, values and formats | Four rows and detailed cards; partner IDs resolve to Phase 2 registry | `app/services/flow_matrix.py`, `app/api/flows.py` | Phase 4 suite: 31 passed |
| Quote endpoint and version | `POST /quotes/auto`, `v1.0.0` | `app/api/flows.py` | Phase 4 suite: 31 passed |
| OAuth2 `quote:write` contract | OpenAPI client-credentials flow; JWT, scope and quota enforcement | `app/api/security.py`, `app/api/flows.py` | Phase 4 suite: 31 passed |
| QuoteRequest exact names, enum and nesting | Pydantic aliases preserve Slide 7 camelCase | `app/schemas/flows.py` | Phase 4 suite: 31 passed |
| QuoteResponse fields, DZD and URI/date formats | Pydantic response model and simulated Core | `app/schemas/flows.py`, `app/legacy/adapter.py` | Phase 4 suite: 31 passed |
| 400, 401, 403 and 429 response documentation | OpenAPI response descriptions/examples; 429 declares `Retry-After` | `app/api/flows.py` | Phase 4 suite: 31 passed |
| Slide 8 sequence and 45,000.00 DZD illustration | Mermaid sequence, web sequence view and simulated Core | This document, `app/templates/flow_matrix.html`, `app/legacy/adapter.py` | Phase 4 suite: 31 passed |
| Simulated integrations and no direct partner-to-Core route | Damage and telematics provider stand-ins are local services; quotes pass through the Phase 4 Core Adapter; garage receipt is local-only | `app/services/damage_assessment.py`, `app/services/telematics.py`, `app/services/garage.py`, `app/legacy/adapter.py`, `app/legacy/simulated_core.py`, `app/api/flows.py` | Current final suite: see `testing_performance_report.md` |

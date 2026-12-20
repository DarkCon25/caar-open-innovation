# API Reference (verified against registered FastAPI routes)

OpenAPI JSON is generated at `/openapi.json`; interactive docs are at `/docs`. JSON is used for API bodies except the form-encoded client-credentials token request. All partner identities and results are simulated.

## Partner-facing / public APIs

| Method and path | Purpose / auth | Request and response | Status / controls |
|---|---|---|---|
| `POST /oauth/token` | Simulated OAuth2 client-credentials token | Form: `grant_type=client_credentials`, `client_id`, `client_secret`; returns `access_token`, `token_type`, `expires_in`, `scope` | 200; invalid credentials 401 |
| `POST /quotes/auto` | Create illustrative quote; Bearer JWT, `quote:write` | `QuoteRequest`: `coverage`; `vehicle.registrationYear`, `brand`, `model`, `fiscalPower`; `driver.birthDate`, `licenseDate`, `wilaya`. Response: `quoteId`, `annualPremium`, `currency`=`DZD`, `validUntil`, `subscriptionUrl` | 200; malformed/invalid body 400; invalid token 401; missing scope 403; quota 429 + `Retry-After`; Core path 503 + retry hint. `X-API-Version: v1.0.0`; result marked simulated |
| `POST /api/integrations/damage-assessments` | Simulated damage assessment; `damage:read` | `DamageAssessmentRequest` to `DamageAssessmentResponse` | 200; 400/401/403/429 as applicable |
| `POST /api/integrations/telematics` | Accept simulated driving record; `telematics:write` | `TelematicsRequest` to `TelematicsRecord` | 202; 400/401/403/429 |
| `POST /api/garages/claim-declarations` | Simulated garage claim declaration; `claim:write` | `GarageClaimRequest` to `GarageClaimResponse`; required `garageId` must match the active tenant stored for the authenticated credential | 202; missing field 422; mismatched tenant 403; auth/quota errors |

The implementation validates `QuoteRequest` in FastAPI and maps it into an internal snake_case Core request. Slide 9 labels the quote as GET, but Slides 7–8 specify POST with a JSON body; POST is retained.

## Public read-only ecosystem APIs

| Method and path | Purpose | Status |
|---|---|---|
| `GET /api/ecosystem` | Keystone, partners, resources, flows, governance | 200 |
| `GET /api/ecosystem/partners` | Six Niche Players | 200 |
| `GET /api/ecosystem/partners/{partner_id}` | One participant | 200 / 404 |
| `GET /api/ecosystem/resources` | CAAR strategic resources | 200 |
| `GET /api/ecosystem/flows` | Ecosystem relationships | 200 |
| `GET /api/flows` | Four Task 2 flow definitions | 200 |
| `GET /api/flows/{flow_id}` | One flow | 200 / 404 |
| `GET /health` | Basic app liveness | 200 |

## Partner-protected data protection workflow

`POST /api/compliance/disclosures/check` requires a valid quote partner bearer JWT with `quote:write`. Body fields: `subject_ref`, `partner_id` (must match authenticated partner), `activity_id`, `purpose`, `legal_basis`, optional `consent_ref`, and `data`. The workflow recognizes `consent`, `contract`, `legal_obligation`, `vital_interests`, `public_task`, and `legitimate_interests`; this checks the configured label and purpose, not whether it applies in law. For `consent`, a matching active consent record is required. It returns only minimized `age_band` and selected vehicle fields. Missing/invalid authentication returns 401; mismatched identity, purpose, basis or consent returns 403; a success is recorded as metadata in the processing logbook. Current policy maps the banks and digital-platform partners to `auto-quote` only.

## Admin-only endpoints

Admin APIs require `X-Security-Admin-Token` set to a private `CAAR_SECURITY_ADMIN_TOKEN`. Responses with sensitive records are not public.

| Method and path | Purpose / status |
|---|---|
| `GET /api/gateway/status`, `GET /api/gateway/partners` | Runtime state and simulated registry; 200 / 403 |
| `GET /api/compliance/dashboard` | Partner lifecycle, register, logs, consent, DPIA, transfer, incident summary; 200 / 403 |
| `GET /api/compliance/register`, `/logbook`, `/breaches` | Protected records; 200 / 403 |
| `POST /api/compliance/register` | Add register activity; 200 / 409 / 422 / 403 |
| `POST /api/compliance/consents` | Create synthetic consent record; 200 / 422 / 403 |
| `POST /api/compliance/consents/{consent_ref}/withdraw` | Withdraw; 200 / 404 / 403 |
| `POST /api/compliance/dpia`, `/transfers`, `/breaches` | Create assessment/incident; 200 / 422 / 403 |
| `POST /api/compliance/breaches/{incident_id}/notifications` | Record notification timestamps and status; 200 / 404 / 422 / 403 |
| `POST /api/compliance/retention/run?anonymize=false` | Delete or anonymize expired demo records; 200 / 403 |
| `POST /api/compliance/partners/{partner_id}/revoke` | Revoke simulated partner; 200 / 404 / 403 |
| `POST /api/compliance/partners/{partner_id}/active?active=true` | Enable/disable; 200 / 404 / 403 |
| `POST /api/compliance/partners/{partner_id}/rotate` | Rotate client secret; 200 / 422 / 403 |
| `GET /internal/metrics`, `GET /internal/health` | Current process metrics/health; 200 / 403 |
| `PUT /internal/simulation/core-mode?mode=available\|slow\|unavailable` | Local Core fault simulation (development/test only); 200 / 403 |
| `GET /internal/reports/{filename}` | Download a local JSON/CSV run report; 200 / 400 / 404 / 403 |
| `POST /api/gateway/demo/traffic` | Simulated Ouedkniss token only; 10,000 bounded in-process quota attempts, not external HTTP calls; 200 / 401 / 403 / 429 |

Admin-protected compliance reads and mutations return 403 when the token is absent or incorrect. Internal error responses are FastAPI JSON `{"detail": ...}`; Pydantic errors use FastAPI validation details. The quote's Retry-After is in seconds. This prototype has no universal problem-details wrapper.

Valid sample bodies are in `sample_requests/quote_auto.json`, `damage_assessment.json`, `telematics.json`, and `garage_claim_declaration.json`. They contain synthetic identifiers only.

## API behavior limits

Quota windows are per process and partner. Core failures return HTTP 503; there are no blind retries. `/gateway` and `/security` server-rendered operational pages are loopback-only; use the admin APIs for programmatic records. `/docs` and `/openapi.json` include public and admin route schemas, but admin credentials are still enforced at request time.

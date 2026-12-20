# Phase 0 — Document Analysis and Architecture Proposal

## Source material reviewed

- Professor workshop: `C:\Users\Bot Med\Downloads\Untitled-presentation.pdf` (13 pages).
- Revised academic report: `C:\Users\Bot Med\Downloads\CAAR_Open_Innovation_Architecture_FINAL.docx` (reviewed paragraphs and tables).
- The supplied master prompts defining the application scope and Python-centred implementation.

The workshop PDF defines four graded tasks (/25 total). The report selects CAAR, preserves those tasks, includes diagrams and executable-style artifacts, and explicitly describes proposed infrastructure and values as simulations. The application will follow those distinctions.

## Findings and inconsistencies

1. **Quote method:** Task 2 (slide 7) and its sequence (slide 8) specify `POST /quotes/auto` with a JSON `QuoteRequest`. Slide 9 shows `GET /quotes/auto`. The implementation will retain `POST`; it submits the request body and matches the normative contract. The discrepancy will appear in API Explorer/help text and the report traceability notes.
2. **Breach notice:** The workshop slide says 72 hours. Law 25-11 amended Law 18-07 and added Article 45 bis 8 with a five-day notice in a specific title concerning criminal-law-enforcement processing. The prototype will not label either period universally applicable to ordinary motor-quote processing. Legal scope must be checked; a 72-hour controller/processor term can only be presented as a proposed contractual commitment.
3. **Case scope:** CAAR is the selected Keystone. SAA appears as an alternative in the professor’s generic framing only. Partner relationships, the legacy Core, prices, customer/claim data, limits and service availability are fictional demonstrations, never CAAR production facts.
4. **Privacy:** Preserve the workshop QuoteRequest fields (`birthDate`, `licenseDate`) for API fidelity. Demonstrate minimization as a separate recommended alternative (age bracket where suitable; avoid licence number and personal data in logs). A consent record/token is not proof of lawful basis by itself.
5. **Legal claims:** The UI and documentation will distinguish workshop assertions, law references, contractual proposals and engineering recommendations. Do not claim all international transfers are prohibited or that the prototype proves data residency or legal compliance.

## Requirements traceability

| Professor requirement | Planned implementation | Python module | Demonstration |
|---|---|---|---|
| Keystone and at least five Niche Players; upstream/downstream | CAAR plus six illustrative partner roles and controlled assets | `app/services/ecosystem.py`, `app/models/partner.py` | Ecosystem page and flow diagram |
| Two inbound and two outbound flows; two-sided value | Damage assessment and telematics inbound; quote and garage repair workflow outbound; value both sides | `app/services/flows.py`, `app/api/integrations.py` | Flow matrix and sample requests |
| Quote contract v1.0.0, `POST /quotes/auto` | Pydantic request/response schemas, date/business validation and stored quote | `app/schemas/quotes.py`, `app/api/quotes.py`, `app/services/quotes.py` | API Explorer and Swagger `/docs` |
| OAuth2-style partner credentials and `quote:write` | Client-credentials token endpoint; password-hashed client secrets; signed, expiring JWT; status and scope verification | `app/core/security.py`, `app/api/auth.py`, `app/api/gateway.py` | Issue token, call quote, test missing scope/invalid token |
| Gateway mediation, quotas, validation, transformation, adapter and response mapping | Ordered gateway dependencies and dedicated adapter; Core inaccessible as public route | `app/api/gateway.py`, `app/core/rate_limiter.py`, `app/services/transformation.py`, `app/legacy/adapter.py` | Successful quote sequence and 401/403/429/503 cases |
| Task 3 OAuth2 + quotas + transformation + end-to-end flow (/6) | Observable request ID, partner/scope/quota checks and public/internal DTO conversion | `app/api/gateway.py`, `app/legacy/` | Gateway monitoring and API demo |
| Garage isolation and compromised credentials | Partner status/revocation, least-privilege scopes, claim-to-garage ownership check, rotation/revocation audit event | `app/api/integrations.py`, `app/services/partners.py` | Own garage accepted; other garage denied |
| Task 4 cyber and personal-data risk countermeasures (/5) | Security/privacy page, consent records, minimum-data handling, processing register/audit, legal caveats | `app/services/privacy.py`, `app/services/audit.py`, `app/templates/security.html` | Auditor view/export and compromised-credential scenario |
| Monitoring and operational traceability | Database-backed request/audit logs, correlation IDs, response/status/latency summaries and filters | `app/services/monitoring.py`, `app/api/monitoring.py` | Monitoring page and request search |
| Simulated Core through an adapter | Deterministic illustrative pricing; availability, delay and controlled error switches | `app/legacy/simulated_core.py`, `app/legacy/adapter.py` | Toggle outage/delay and observe 503 |
| High-traffic challenge (10,000/min) | Bounded, synchronous local simulation with configured limits; no uncontrolled external load | `app/services/traffic_simulator.py`, `app/core/rate_limiter.py` | Safe scenario report: accepted, 429, 503 and Core call count |
| API Explorer and HTTP errors | Endpoint catalog and same authentication/Gateway logic for API test calls | `app/api/explorer.py`, `app/templates/api_explorer.html` | Browser form and `/docs` |
| Database-backed application and clean initialization | SQLite, SQLAlchemy models, seed/init commands and fictional records | `app/database/`, `scripts/` | Initialize clean DB then log in and browse records |
| Technical quality / consistent executable artifacts (/5) | Modular Python, tests, accurate examples and limitations documentation | `tests/`, `README.md`, `docs/` | Pytest report and walkthrough |
| Grading total and alignment | Keep task mapping visible and preserve the 4/5/6/5/5 weighting | `docs/phase0_analysis.md` | Requirements/grading alignment page |

## Proposed architecture

A Python modular monolith is appropriate for a single-computer academic demonstration: one FastAPI process serves REST APIs and Jinja2 pages, while routers and services keep boundaries explicit. SQLite persists users, roles, partners/scopes, quotes, claims/repair orders, certificates, inbound records, consents, request logs, audit events, settings and simulation results.

Partner calls pass through a common Gateway dependency: assign correlation ID → verify bearer JWT signature/expiry and partner status → check scope and resource ownership → apply per-partner/global limits → validate public schema → transform to an internal DTO → call `LegacyCoreAdapter` → map response/error → persist sanitized request/audit records. The adapter alone calls `SimulatedLegacyCore`; no public Core route is created.

The website uses server-rendered Jinja2, semantic HTML and a local CSS file. Python services supply every business-data view. Browser forms perform administrative changes; JSON remains the REST exchange format. The dashboard reports stored simulation data and visibly labels it simulated.

## Proposed project structure

```text
app/
  main.py
  core/       config.py, security.py, rate_limiter.py, logging_config.py
  database/   database.py, models.py, seed.py
  schemas/    quotes.py, integrations.py, partners.py
  api/        auth.py, gateway.py, quotes.py, partners.py, integrations.py, monitoring.py
  services/   ecosystem.py, flows.py, quotes.py, transformation.py, partners.py,
              audit.py, privacy.py, monitoring.py, traffic_simulator.py
  legacy/     simulated_core.py, adapter.py
  web/        routes.py
  templates/  base.html, dashboard.html, ecosystem.html, flows.html, partners.html,
              api_gateway.html, api_explorer.html, security.html, monitoring.html
  static/css/ app.css
tests/
scripts/      init_db.py, seed_data.py
sample_requests/
docs/         phase0_analysis.md, architecture.md
README.md
requirements.txt
.env.example
```

## Implementation decisions and limits

- Python 3.11+; FastAPI, Pydantic, SQLAlchemy, SQLite, Jinja2, Uvicorn, PyJWT, a maintained password-hashing library, HTTPX and pytest.
- Admin web login uses password hashes and signed server-side session cookies; partner machine clients use OAuth2-style client credentials and signed JWT access tokens. Keep the flows distinct.
- Hash partner secrets with a password-hashing function; reveal generated secret only once. A simulation has no production secret vault.
- Initial rate limiter is safe for one process; document that multiple workers require shared state (e.g. Redis). Simulation caps work and never sends 10,000 real requests.
- Keep demonstration data fictional and logs free of passwords, client secrets, full tokens and unnecessary personal fields.
- Tests are required by both supplied prompts and will be run during the testing phase; no result is claimed at Phase 0.

## Approved implementation sequence

1. **Phase 1 — Project Foundation:** configuration, database, base templates, application startup and health endpoint. Completed.
2. **Phase 2 — Ecosystem Mapping:** Keystone/Niche Player models, slide 3–5 principles, resources, relationships, read-only API and ecosystem page. Completed.
3. **Phase 3 — Open Innovation Flows:** the professor's formal flow matrix and flow demonstrations.
4. **Phase 4 — API Gateway:** OAuth2/JWT, scopes, quotas, quote API, transformations and Legacy Core adapter.
5. **Phase 5 — Security and Compliance:** partner isolation, audit, consent simulation and data protection.
6. **Phase 6 — Monitoring and Traffic Simulation:** operational views, Core outage and bounded high-traffic scenario.
7. **Phase 7 — Testing and Delivery:** full automated verification, documentation, API examples and final compliance matrix.

# Professor Requirements Traceability Matrix

Status is evidence-based and does not predict a grade. Category maximums are the workshop grading weights.

| Category | Maximum points |
|---|---:|
| Ecosystem Mapping | 4 |
| Open Innovation Matrix | 5 |
| Gateway Architecture | 6 |
| Risks and Countermeasures | 5 |
| Technical Quality | 5 |
| **Total** | **25** |

## Task 1 — Ecosystem Mapping (4 points)

| Requirement | Workshop slide/task | Implemented feature | Source | Test evidence | Status |
|---|---|---|---|---|---|
| CAAR is Keystone; distinguish it from Niche Players | Slides 3–4, Task 1 | CAAR is pivot with six specialist contributors/consumers | `app/services/ecosystem.py`, `app/schemas/ecosystem.py`, `docs/phase2_ecosystem.md` | `tests/test_ecosystem.py::test_caar_is_the_keystone`, `test_all_six_niche_players_have_correct_classification` | Verified |
| Six Niche Players and three upstream / three downstream | Slide 4 | InsurTech, Car Makers, Automotive Experts upstream; Garages, Banks, Digital Platforms downstream | `app/services/ecosystem.py`, `app/templates/ecosystem.html` | ecosystem direction and service tests | Verified |
| Five CAAR resources identified | Slides 3–4 | Customer base, claims history, pricing capability, insurance license, legacy information system | `app/services/ecosystem.py` | `test_caar_resource_retrieval` | Verified |
| Rules, not content; fair access; directions explicit | Slide 5 | Governance explanations, role/scoped access and arrows | `app/services/ecosystem.py`, `ecosystem.html`, `phase2_ecosystem.md` | `test_slide_five_governance_principles_are_exposed`, direction tests | Verified; production fair-access governance is not implemented |

## Task 2 — Open Innovation Flow Matrix (5 points)

| Requirement | Workshop slide/task | Implemented feature | Source | Test evidence | Status |
|---|---|---|---|---|---|
| Inbound AI damage recognition | Slide 6 | REST request with image references; deterministic local assessment | `app/api/flows.py`, `app/services/damage_assessment.py`, `flow_matrix.py` | `test_damage_assessment_simulator_returns_structured_result` | Simulated boundary only; no external AI provider call |
| Inbound telematics | Slide 6 | Partner-authenticated REST request; 202 accepted structured result | `app/api/flows.py`, `app/services/telematics.py` | `test_telematics_ingestion_accepts_and_structures_data` | Verified as simulation; no MQTT broker/queue |
| Outbound instant quote | Slides 6–8 | `POST /quotes/auto`, exact public shape, Gateway/Core Adapter flow | `app/api/flows.py`, `app/schemas/flows.py`, `app/services/transformation.py` | quote contract and integrated OAuth/token tests | Verified; quote calculation is simulated |
| Outbound claim / garage repair order | Slide 6 | Contract, partner scope/tenant check, local garage acknowledgement | `app/api/flows.py`, `app/services/garage.py`, `GarageClaim*` schema | garage declaration and tenant tests | Partial: acknowledgment is simulated in-process; no outbound network call/webhook delivery |
| Source/destination, direction, value, data, protocol, security and privacy for each row | Slide 6 | Matrix, detail cards and phase 3 explanation | `app/services/flow_matrix.py`, `app/templates/flow_matrix.html`, docs | matrix/schema/page tests | Partial: docs specify all; integrations are simulated and the damage/garage provider calls are not real outbound transport |
| Quote contract v1.0.0 and scope | Slides 7–8 | `POST /quotes/auto`, `quote:write`, aliased JSON contract, DZD response | `app/api/flows.py`, `app/schemas/flows.py` | quote API/schema/OpenAPI tests | Verified |
| 200, 400, 401, 403, 429 with Retry-After | Slide 7 | Explicit quote OpenAPI responses and runtime dependencies | `app/api/flows.py`, `app/api/security.py`, `app/main.py` | `tests/test_gateway.py` quote invalid/auth/scope/quota tests | Verified; 503 is also documented for Core failure |
| Slide 7/8 POST vs Slide 9 GET discrepancy | Slide 9 | POST retained for JSON request body and discrepancy explained | API reference, `phase0_analysis.md`, `phase4_gateway.md` | OpenAPI test | Verified |

## Task 3 — Gateway Architecture (6 points)

| Requirement | Workshop slide/task | Implemented feature | Source | Test evidence | Status |
|---|---|---|---|---|---|
| Partner token endpoint, JWT validation and scope authorization | Task 3 | Local client credentials, signed short-lived JWT, claims/partner/scope checks | `app/api/security.py`, `app/services/gateway.py` | OAuth token, invalid/expired JWT and insufficient scope tests | Verified within simulation scope |
| Partner-specific quota and 429/Retry-After | Task 3 | Sliding per-partner process window | `app/services/gateway.py` | quota test and actual load reports | Verified; one process only |
| Request validation and transformation | Task 3 | Pydantic contract and public/Core DTO mapping | `app/schemas/flows.py`, `app/services/transformation.py` | quote contract tests | Verified |
| Core Adapter and simulated Legacy Core | Task 3 | Adapter is sole quote path, timeout, bounded concurrency, deterministic Core | `app/legacy/adapter.py`, `simulated_core.py` | success, timeout, unavailable, open and half-open tests | Verified; no CAAR connection |
| Error handling, structured logging, monitoring | Task 3 | 400/401/403/429/503 paths, correlation ID, safe event metadata, bounded metrics | `app/main.py`, `app/services/monitoring.py`, `gateway.py` | monitoring/logging tests and live HTTP scenarios | Verified; process-local metrics |
| Full request flow | Slides 7–8 | Token → partner quote → adapter → Core → response | API docs and architecture diagram | End-to-end token-and-quote test | Verified |

## Task 4 — Risks and Countermeasures (5 points)

| Requirement | Workshop slide/task | Implemented feature | Source | Test evidence | Status |
|---|---|---|---|---|---|
| Compromised garage credential, least privilege, isolation, revocation, rotation | Slides 10–11 | Separate claim scope, garage tenant match, lifecycle rotation/revocation, anomaly metadata | `app/services/gateway.py`, `app/api/flows.py`, `app/api/compliance.py` | tenant rejection event; rotation, revocation, scope tests | Verified as simulation |
| Personal data exposure / unauthorized use | Slides 10–11 | Admin-protected records, scoped disclosure check, partner binding, minimization and consent matching | `app/api/compliance.py`, `app/services/privacy.py` | authenticated disclosure, basis/consent, minimization/log tests | Partial: quote API retains required exact dates; disclosure control is separate; no ANPDP filing, location enforcement, processor contract, mTLS or HMAC |
| Processing register and logbook | Task 4 | Synthetic SQLite register and metadata-only logbook | `models.py`, `privacy.py`, `compliance.py` | seed/API and logbook tests | Verified as academic record model |
| DPIA and international transfer assessment | Task 4 | Pending workflow records with completeness-gated transfer status | `privacy.py`, `compliance.py` | assessment status tests | Workflow only; no formal legal assessment |
| Retention/deletion | Task 4 | Expiration and delete/anonymize demonstration with event | `privacy.py`, `compliance.py` | retention tests | Verified for synthetic stored records |
| Breach response and legal deadlines | Task 4 | Awareness timestamp, incident register, separate 72h internal target and five-day limited-scope reference | `privacy.py`, `compliance.py`, `phase5-security-compliance.md` | service and API/dashboard incident tests | Verified as simulation; five-day rule not presented as general insurance deadline |
| Law 18-07 / 25-11 and legal caveats | Task 4 | Official Gazette references; title/scope distinction; no certification claim | `phase5-security-compliance.md`, `technical_architecture.md` | documentation cross-check | Legal discussion only, not formal legal opinion |

## Technical Quality (5 points)

| Requirement | Evidence | Status |
|---|---|---|
| Python-centered modular app; Jinja2 and CSS interface | `app/`, runtime dependencies and rendered page checks | Verified |
| SQLite data, API docs, startup and setup | app lifespan, SQLAlchemy init, README and Windows guide | Verified; schema updates are additive code, not versioned migrations |
| Tests across ecosystem, API, auth, privacy, monitoring and resilience | `tests/` and final report | See actual final test count in `testing_performance_report.md` |
| Accurate performance claim | saved 10,000 request JSON/CSV report | Completed 10,000 responses; 84.60s dispatch span, target 60s not met |
| Consistent diagrams and final documentation | `architecture_diagrams.md`, API/architecture/learning/demo docs | Verified except explicitly identified simulated egress limits |

No self-awarded mark is provided. The professor's assessment remains independent.

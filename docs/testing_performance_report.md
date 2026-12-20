# Testing and Performance Report — Phase 7

Date: 2026-12-18. All tests and HTTP checks were run against this local academic simulation. No external CAAR integration was tested.

## Automated suite

| Test suite | Expected | Actual | Result | Notes |
|---|---|---|---|---|
| `tests/test_ecosystem.py` | Ecosystem players, directions, resources and APIs behave as specified | Passed within full suite | PASS | Six participants and five strategic resource records are covered |
| `tests/test_flows.py` | Four flow records, quote contract, damage/telematics/garage examples and pages | Passed within full suite | PASS | Provider effects are local simulations |
| `tests/test_gateway.py` | OAuth2 token, JWT failures, scope, quota, 429 header, traffic counter, Core 503/breaker/recovery and safe logs | Passed within full suite | PASS | Includes integration HTTP calls through FastAPI TestClient |
| `tests/test_phase5.py` | Tenant isolation, lifecycle, consent, minimization, records, retention, breach and admin/disclosure controls | Passed within full suite | PASS | Added authenticated disclosure and incident API/dashboard cases |
| `tests/test_monitoring_phase6.py` | Bounded metrics, endpoint authorization, latency summaries and dashboard values | Passed within full suite | PASS | Uses process-local monitoring state |
| `python -m pytest -q` | Entire test suite passes | **97 passed, 0 failed** | PASS | One upstream Starlette/httpx deprecation warning (see below) |
| `python -m compileall -q app scripts tests` | All project Python files compile | Completed successfully | PASS | Does not replace runtime tests |
| Updated report artifacts | Word/PDF can be opened and diagram pages reflect current implementation | Phase 7 DOCX opened successfully in Microsoft Word; PDF contains 13 pages and updated diagrams/notes | PASS | Use `CAAR_Open_Innovation_Architecture_PHASE7_HANDOVER.docx` and `CAAR_Open_Innovation_Architecture_FINAL.pdf` |

The only warning is emitted from the configured Starlette TestClient integration: it reports that use of `httpx` with `starlette.testclient` is deprecated and suggests `httpx2`. It did not fail any test. No valid test was removed or weakened to obtain this result.

During the first run after making `garageId` required, one old garage API test fixture omitted that now-required field and returned 422 instead of its expected 202. The implementation requirement was retained; the fixture was corrected to supply the database-mapped synthetic tenant. The final rerun is the 97-pass result above.

Representative named regression tests (each passed in the final full run):

| Test name | Expected | Actual | Result |
|---|---|---|---|
| `test_oauth_client_credentials_issues_token_and_invalid_credentials_rejected` | Issue token, then complete a quote; reject invalid credentials | Passed | PASS |
| `test_invalid_and_expired_jwt_return_401` | Reject missing, malformed and expired bearer tokens | Passed | PASS |
| `test_correct_scope_quote_success_and_insufficient_scope` | Allow authorized quote and reject Garage scope | Passed | PASS |
| `test_partner_quota_returns_429_retry_after` | Return 429 and a positive retry hint after quota | Passed | PASS |
| `test_timeout_unavailable_and_open_circuit_return_503` | Return 503 on Core timeout/outage and reject while breaker is open | Passed | PASS |
| `test_half_open_circuit_allows_only_one_recovery_probe` | Permit only one probe and close after success | Passed | PASS |
| `test_garage_isolation_endpoint_enforces_tenant` | Reject cross-garage request and persist an authorization event | Passed | PASS |
| `test_compliance_reads_require_admin_and_disclosure_requires_authenticated_scoped_partner` | Protect records, bind caller, minimize allowed data, reject unknown basis | Passed | PASS |
| `test_consent_admin_api_gates_partner_disclosure_and_withdrawal` | Require admin grant, allow matching consent, deny after withdrawal | Passed | PASS |
| `test_breach_incident_route_parses_awareness_and_dashboard_reflects_it` | Parse ISO awareness time, calculate scope-aware deadline and render incident | Passed | PASS |
| `test_metrics_endpoint_requires_admin_token` | Deny internal metrics without admin token | Passed | PASS |
| `test_metrics_endpoint_returns_http_and_core_metrics_for_admin` | Return HTTP/Core metrics with correct admin token | Passed | PASS |

## Integrated HTTP smoke test

The app was started as a fresh process on `127.0.0.1:8002` with disposable `data/phase7_verification.db`, isolated from any pre-existing app on port 8000. `python -m scripts.simulate_traffic` is also run against this process as detailed below.

| Test | Expected | Actual | Result |
|---|---|---|---|
| `/health`, `/`, `/ecosystem`, `/flows`, `/gateway`, `/security`, `/docs`, `/openapi.json`, CSS | HTTP 200 | All returned 200 | PASS |
| OpenAPI required route inventory | Token, quote, damage, telematics, garage, internal metrics operations present | All present | PASS |
| OAuth2 client credentials then quote | Token and HTTP 200 DZD QuoteResponse | Successful | PASS |
| Invalid bearer | 401; no quote | HTTP 401 | PASS |
| Garage token on quote route | 403; no quote | HTTP 403 | PASS |
| Garage A requests another garage | 403 and event | HTTP 403; security event persisted | PASS |
| Authenticated partner disclosure | Minimized fields returned and log saved | Age band + three selected vehicle fields; log stored | PASS |
| Unknown legal-basis label | 403 | HTTP 403 | PASS |
| Compliance register read without admin token | 403 | HTTP 403; correct token returns 200 | PASS |
| Create incident with awareness timestamp | Save and calculate the scoped deadline | HTTP 200; timestamp/deadline visible in incident API | PASS |
| Core unavailable | 503, breaker opens, later calls rejected | Four HTTP 503; breaker open | PASS |
| Core recovery | One probe succeeds and closes breaker | HTTP 200; breaker closed | PASS |
| Partner quota excess | 429 and Retry-After | HTTP 429 and header present | PASS |
| Internal metrics | 200 with authorized header | 200 with monitoring data | PASS |

Integrated smoke summary: **24/24 checks passed**. These checks included 401, 403, 429, 503, quote success, privacy, isolation, incident and recovery paths. A separate automated end-to-end case also created consent through the admin API, performed a scoped disclosure, withdrew consent, and verified the next disclosure was rejected.

After the final garage-tenant change, Uvicorn was started from the final source on `127.0.0.1:8003` with a disposable database. A fresh live smoke pass returned **13/13**: health, homepage, ecosystem, flows, both local dashboards, Swagger, OpenAPI, CSS, OAuth2 garage token, DB-mapped tenant accepted (202), mismatched tenant denied (403), and admin metrics reflected the authorization event. The disposable process and database were then stopped/removed.

## Performance / 10,000-request run

The original saved Phase 6 run at `127.0.0.1:8001` is preserved. A final Phase 7 run used an isolated app process on port 8002 and a fresh SQLite database. It sent 10,000 actual HTTP POSTs using 128 workers with a 60-second target.

### Final Phase 7 run

Artifacts: `data/reports/phase6-20261218-213535-bb61ca0a.json` and `.csv`.

| Measure | Observed |
|---|---:|
| Requests offered / responses received | 10,000 / 10,000 |
| HTTP 200 / HTTP 429 | 112 / 9,888 |
| Gateway quota admissions / Core forwarded | 112 / 112 |
| Transport errors | 0 |
| Dispatch span / observed offer rate | 81.801 s / 122.25 requests/s |
| Full run duration / completion rate | 82.571 s / 121.11 requests/s |
| Target offer rate | 166.67 requests/s |
| Average / minimum / maximum latency | 1,046.17 / 32.58 / 6,222.40 ms |
| Median / p95 / p99 latency | 867.91 / 2,435.64 / 3,478.61 ms |

Result: all responses were received, but the 60-second target was **not met**. Dispatch lasted 81.801 seconds. The observed span crossed two partner quota windows, resulting in 112 admitted/forwarded calls and 9,888 quota responses. This is a measurement for this local machine/configuration only.

### Previously completed baseline run (preserved)

| Measure | Observed |
|---|---:|
| Offered / received | 10,000 / 10,000 |
| HTTP 200 / 429 | 120 / 9,880 |
| Gateway admitted / Core forwarded | 120 / 120 |
| Transport errors | 0 |
| Dispatch span / observed offer rate | 84.60 s / 118.21 requests/s |
| Full completion / completion rate | 85.17 s / 117.41 requests/s |
| Average / median / p95 / p99 latency | 1,081.30 / 849.53 / 2,579.73 / 3,527.61 ms |

Result: completed all requests but did **not** meet the 60-second target. See `data/reports/phase6-20261218-205738-7f18c857.json` and `.csv`.

## Other saved HTTP scenarios

The prior saved reports verify valid quote, all-invalid body, Core unavailable and breaker/recovery/slow timeout cases. Their exact filenames and values are in `docs/phase6_monitoring_performance.md`. Keep the reports as machine-specific local evidence, not as a production capacity claim.

## Test limitations

- This is an academic prototype and a single-machine test. It does not test distributed workers, production databases, real partners, TLS or a production identity provider.
- The local machine did not meet the 10,000/60 target in the previously completed full run. The final run report must be read directly for its exact result; no target success is presumed.
- User-interface testing was HTTP render/status smoke testing, not exhaustive browser automation or a formal accessibility audit.

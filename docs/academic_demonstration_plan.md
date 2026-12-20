# Academic Demonstration Plan

Use the local simulation only. Start Uvicorn from the project root, open the website and Swagger UI, and keep the `.env` values private. Do not rely on external CAAR access.

| # | What to open | Action | Expected result | Concept demonstrated |
|---:|---|---|---|---|
| 1 | `/` | Introduce purpose and academic scope | Phase 7 overview says simulated | Scope and Python-centred implementation |
| 2 | `/ecosystem` | Point to CAAR and six partners | Keystone centered; 3 inbound and 3 outbound participants | Keystone vs Niche Players |
| 3 | `/ecosystem` diagram and `/flows` | Trace incoming and outgoing arrows | Four separate Task 2 rows and values | Inbound/outbound open innovation |
| 4 | `/flows` | Review data, protocols and quote contract | Request fields and `POST /quotes/auto`, v1.0.0 | Flow matrix and API contract |
| 5 | `/docs` → `POST /oauth/token` | Enter simulated client ID and local client secret from `.env` | 200 token with scopes and lifetime | OAuth2-style client credentials and JWT |
| 6 | `/docs` → `POST /quotes/auto` | Authorize with Ouedkniss/bank token and submit sample request | 200 QuoteResponse, DZD, simulated marker | JWT, quote scope, transformation and Core Adapter |
| 7 | `/docs` → quote endpoint | Try no token, invalid token, then Garage token | 401 invalid identity; 403 wrong scope | Authentication vs authorization |
| 8 | PowerShell | Send repeated quote calls quickly (e.g. loop `Invoke-RestMethod`, catch errors) | After partner quota is consumed, 429 and `Retry-After` | Per-partner throttling |
| 9 | Admin-only `/internal/simulation/core-mode` from Swagger | Set unavailable; call quote repeatedly; then set available | 503 and breaker behavior; recovery probe then success | Failure isolation, circuit breaker, recovery |
| 10 | `/security`; admin-only `/api/compliance/*` | Review synthetic register, disclosure minimization, consent, DPIA, transfers, incident workflow | Admin APIs reject missing token; allowed scoped disclosure is minimized/logged | Privacy and security controls, limited legal workflow |
| 11 | `/gateway` | Refresh after requests | Measured counts, latency and Core/breaker status | Operational monitoring |
| 12 | `data/reports/` and testing report | Show full-load JSON/CSV summary | 10,000 HTTP responses; observed 84.60s dispatch span, 118.21 req/s; 60s target not met | Honest load-test interpretation and quotas |
| 13 | README limitations and legal doc | Explain process-local state, simulated systems, no certification and scoped five-day rule | Limits stated without overclaim | Academic rigor and future work |

Use `/internal/simulation/core-mode` only when `APP_ENV` is development or test. The security dashboard is local-only; internal APIs use the secret admin header. Avoid placing a real token or secret in screenshots. Recommended future work: implement real mock-server transports for the damage/garage provider boundaries, durable distributed quotas/metrics, versioned schema migrations, production-grade secret management and formal legal review.

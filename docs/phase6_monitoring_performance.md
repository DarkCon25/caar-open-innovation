# Phase 6 — Monitoring, performance and resilience

## Scope and architecture

Monitoring measures the existing FastAPI request path, Gateway OAuth/quota decisions, and the existing Core adapter/circuit breaker. It does not add a second quota or breaker. HTTP and Core samples use bounded process memory; restart clears those live samples. The current partner quotas and API contracts remain the source of Gateway decisions. Core calls have a configurable concurrency ceiling (`CAAR_CORE_MAX_CONCURRENCY`, default 16) and the existing request timeout. The adapter makes no automatic retries.

`GET /internal/metrics`, `GET /internal/health`, the legacy Gateway status/partner registry, Core simulation controls, and report downloads require `X-Security-Admin-Token`. Failure controls are additionally limited to development/test. Set a private `CAAR_SECURITY_ADMIN_TOKEN` in `.env`; never use the example placeholder as a production secret. `/gateway` adds a concise live latency/throughput/Core view and only serves localhost clients. Detailed monitoring JSON remains behind the admin token.

The CLI uses real HTTP POST requests against the running `/quotes/auto` endpoint, authenticates through `/oauth/token`, supports a bounded thread pool, paced request rate, valid/invalid/mixed bodies and controlled Core modes, then writes one JSON summary (including per-request records) and one CSV under `data/reports/`. The admin API can download these reports. This avoids a DB commit for each 429; quota denials remain represented in process counters and bounded recent events.

## Run locally on Windows

1. Ensure `.env` has generated Gateway partner credentials and a private admin token. If not, run `python scripts\initialize_gateway_secrets.py` and set `CAAR_SECURITY_ADMIN_TOKEN` to a private value.
2. Install the simulator/test tools with `pip install -r requirements-dev.txt` (the simulator uses the Python HTTPX client). Start the app in terminal 1: `start.cmd` (or `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log`).
3. In terminal 2, from the project root, run a short request: `python -m scripts.simulate_traffic --count 20 --workers 8 --duration 5`.
4. Run the required one-minute scenario: `python -m scripts.simulate_traffic --count 10000 --workers 128 --duration 60 --partner ouedkniss --distribution valid`.
5. Failure and recovery scenarios: `python -m scripts.simulate_traffic --count 30 --workers 10 --duration 5 --failure unavailable`, then `python -m scripts.simulate_traffic --count 30 --workers 10 --duration 20 --failure slow`. Each invocation restores the Core mode to `available`; the existing breaker still recovers according to `CAAR_CIRCUIT_RECOVERY_SECONDS`.
6. Invalid traffic: `python -m scripts.simulate_traffic --count 100 --workers 16 --duration 10 --distribution mixed --invalid-percent 20`.
7. Inspect `/gateway`, then download a saved report from `GET /internal/reports/{filename}` with the admin header. `GET /internal/metrics` and `/internal/health` are also admin protected.

Examples accept `--base-url`, `--count`, `--workers`, `--rps`, `--duration`, `--partner`, `--distribution`, `--invalid-percent`, `--failure`, and `--admin-token`. Do not run multiple simulations concurrently against the same process: the counters and Gateway quotas are shared process state. With the default Ouedkniss 60/min quota, a paced 10,000-in-60s run is expected to produce many HTTP 429 responses; this checks the real quota’s behavior and does not mean all 10,000 requests reached Core.

## Metric meanings and limits

- **Offered**: HTTP work submitted by the client; **received/completed**: responses received by the client (transport failures are recorded as status 0). Reports separate offer scheduling duration/RPS from full completion duration/RPS.
- **Accepted**: Gateway quota admissions during the run; **rejected**: non-200 HTTP responses in the client report. These answer different questions: e.g. an admitted request can later fail validation or Core.
- **Forwarded**: change in the Core adapter’s call counter. Breaker-open rejections are not forwarded.
- HTTP status groups include 2xx/4xx/5xx and explicit 429/503; latency includes average, min/max, median, p95 and p99. Throughput uses the last 60 seconds and UTC minute buckets.
- Metrics are per process, not distributed or durable telemetry. CLI reports are durable local JSON/CSV artifacts. Core, partner systems, and all quote results remain academic simulations.
- Actual machine-dependent 10,000/60 performance results must be recorded from the generated report; do not infer them from the in-process Phase 4 demonstration.

## Executed verification (2026-12-18)

The final full-load run used the running local app at `127.0.0.1:8001`, Ouedkniss credentials, 128 client workers and a 166.67 requests/second target:

| Measure | Observed result |
|---|---:|
| Requests offered / responses received | 10,000 / 10,000 |
| HTTP 200 / HTTP 429 | 120 / 9,880 |
| Gateway admitted / Core forwarded | 120 / 120 |
| Transport errors | 0 |
| Actual dispatch span / observed offer rate | 84.60 s / 118.21 req/s |
| Full completion time / completion rate | 85.17 s / 117.41 req/s |
| Latency average / median / p95 / p99 | 1,081.30 / 849.53 / 2,579.73 / 3,527.61 ms |

The local Windows run therefore completed all 10,000 real HTTP requests but **did not meet the 60-second target**. The observed dispatch rate was 118.21 req/s, below the requested 166.67 req/s. The actual 84.60-second dispatch span crossed two 60-second quota windows, explaining the 120 admitted requests; 9,880 were rejected with 429. Report: `data/reports/phase6-20261218-205738-7f18c857.json` and `.csv`. This is an observed limit of this machine and this local app configuration; it is not evidence that the target rate was achieved.

Additional actual HTTP runs: 20 valid Banks requests returned 200; 20 invalid requests returned 400 and forwarded 0 calls; five requests under simulated Core unavailability returned 503 after three were forwarded; after the breaker recovery interval, two valid requests returned 200; three slow-Core requests timed out with 503, and after recovery two more returned 200. Reports for each run are saved in the same reports directory. The admin-protected report-download endpoint returned HTTP 200 for the full-load JSON artifact.

Verification commands executed: `python -m compileall -q app scripts tests` and `python -m pytest -q` (94 passed, one upstream Starlette/httpx deprecation warning).

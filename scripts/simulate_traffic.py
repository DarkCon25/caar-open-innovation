"""Send reproducible real HTTP traffic to the running local quote endpoint."""
from __future__ import annotations

import argparse
import csv
import json
import os
import threading
import time
import urllib.parse
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from uuid import uuid4
import httpx

from app.core.config import PROJECT_ROOT, settings

PAYLOAD = {"coverage":"TIERS","vehicle":{"registrationYear":2022,"brand":"Renault","model":"Clio","fiscalPower":6},
           "driver":{"birthDate":"1998-05-10","licenseDate":"2018-06-15","wilaya":"Annaba"}}
def http(method: str, url: str, data: bytes | None = None, headers: dict | None = None, timeout: float = 30):
    request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response: return response.status, response.read()
    except urllib.error.HTTPError as error: return error.code, error.read()


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return round(ordered[min(len(ordered)-1, int((len(ordered)-1)*p))], 2) if ordered else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--workers", type=int, default=32)
    parser.add_argument("--rps", type=float, default=0, help="Target request rate; 0 uses --duration evenly")
    parser.add_argument("--duration", type=float, default=10, help="Seconds over which requests are offered")
    parser.add_argument("--partner", choices=["ouedkniss", "banks", "garages", "telematics", "insurtech"], default="ouedkniss")
    parser.add_argument("--distribution", choices=["valid", "invalid", "mixed"], default="valid")
    parser.add_argument("--invalid-percent", type=float, default=10)
    parser.add_argument("--failure", choices=["none", "slow", "unavailable"], default="none")
    parser.add_argument("--admin-token", default=os.getenv("CAAR_SECURITY_ADMIN_TOKEN", settings.security_admin_token))
    args = parser.parse_args()
    if args.count < 1 or args.workers < 1 or args.duration <= 0 or args.rps < 0 or not 0 <= args.invalid_percent <= 100:
        parser.error("count/workers/duration must be positive; rps nonnegative; invalid-percent from 0 to 100")
    base = args.base_url.rstrip("/")
    partner_vars = {"ouedkniss":("ouedkniss_client_id","ouedkniss_client_secret"),"banks":("banks_client_id","banks_client_secret"),
                    "garages":("garage_client_id","garage_client_secret"),"telematics":("telematics_client_id","telematics_client_secret"),
                    "insurtech":("insurtech_client_id","insurtech_client_secret")}
    client_id, client_secret = (getattr(settings, n) for n in partner_vars[args.partner])
    if not client_id or not client_secret: parser.error("partner credentials are empty; generate/populate them in .env first")
    token_status, token_body = http("POST", base+"/oauth/token", urllib.parse.urlencode({"grant_type":"client_credentials","client_id":client_id,"client_secret":client_secret}).encode(), {"Content-Type":"application/x-www-form-urlencoded"})
    if token_status != 200: raise SystemExit(f"OAuth token request failed: HTTP {token_status}: {token_body[:300].decode(errors='replace')}")
    token = json.loads(token_body)["access_token"]
    admin_headers = {"X-Security-Admin-Token": args.admin_token} if args.admin_token else {}
    if not args.admin_token: raise SystemExit("A configured CAAR_SECURITY_ADMIN_TOKEN is required to read protected baseline/final metrics")
    metric_status, metric_body = http("GET", base+"/internal/metrics", headers=admin_headers)
    if metric_status != 200: raise SystemExit(f"Protected monitoring access failed (HTTP {metric_status}); configure CAAR_SECURITY_ADMIN_TOKEN in .env")
    baseline = json.loads(metric_body)
    if args.failure != "none":
        if not args.admin_token: raise SystemExit("Failure mode needs CAAR_SECURITY_ADMIN_TOKEN in .env or --admin-token")
        status, body = http("PUT", base+"/internal/simulation/core-mode?mode="+args.failure, headers=admin_headers)
        if status != 200: raise SystemExit(f"Cannot set Core scenario (HTTP {status}): {body[:300].decode(errors='replace')}")
    run_id = str(uuid4())
    invalid_ratio = args.invalid_percent/100 if args.distribution == "mixed" else (1 if args.distribution == "invalid" else 0)
    offered_rps = args.rps if args.rps > 0 else args.count/args.duration
    records=[]
    limits=httpx.Limits(max_connections=args.workers, max_keepalive_connections=args.workers)
    client=httpx.Client(timeout=30, limits=limits, trust_env=False)
    pool=ThreadPoolExecutor(max_workers=args.workers)
    ready=threading.Barrier(args.workers)
    def warm_worker(): ready.wait(timeout=15)
    for future in [pool.submit(warm_worker) for _ in range(args.workers)]: future.result()
    started=time.perf_counter()
    start_wall=datetime.now(timezone.utc).isoformat()
    def send(index: int):
        dispatch_offset=time.perf_counter()-started
        invalid=(index % 100) < invalid_ratio*100
        payload={"coverage":"INVALID"} if invalid else PAYLOAD
        headers={"Authorization":"Bearer "+token,"X-Simulation-Run-ID":run_id,"X-Correlation-ID":f"{run_id}-{index}"}
        before=time.perf_counter()
        try:
            response=client.post(base+"/quotes/auto", json=payload, headers=headers)
            status=response.status_code; error=""
        except Exception as exc:
            status=0; error=type(exc).__name__+": "+str(exc)
        return {"index":index,"status":status,"latency_ms":round((time.perf_counter()-before)*1000,2),
                "dispatch_offset_seconds":round(dispatch_offset,4),"invalid":invalid,"error":error}

    try:
        futures=[]
        for i in range(args.count):
            due=started+i/offered_rps
            delay=due-time.perf_counter()
            if delay>0: time.sleep(delay)
            futures.append(pool.submit(send,i))
        for future in as_completed(futures): records.append(future.result())
    finally:
        pool.shutdown(wait=True)
        client.close()
        if args.failure != "none" and args.admin_token:
            http("PUT", base+"/internal/simulation/core-mode?mode=available", headers=admin_headers)
    elapsed = time.perf_counter()-started
    metric_status, metric_body = http("GET", base+"/internal/metrics", headers=admin_headers)
    final_metrics = json.loads(metric_body) if metric_status == 200 else {}
    counts = Counter(str(r["status"]) for r in records)
    latencies = [r["latency_ms"] for r in records]
    offered = len(records)
    dispatch_span = max((r["dispatch_offset_seconds"] for r in records), default=0)-min((r["dispatch_offset_seconds"] for r in records), default=0)+(1/offered_rps)
    before_m = baseline["monitoring"]["requests"]; after_m = final_metrics.get("monitoring",{}).get("requests",{})
    before_c = baseline["core"]["forwarded"]; after_c = final_metrics.get("core",{}).get("forwarded",before_c)
    report = {"run_id":run_id,"scenario":args.failure if args.failure != "none" else args.distribution,
              "partner":args.partner,"started_at":start_wall,"ended_at":datetime.now(timezone.utc).isoformat(),
              "requested_count":args.count,"offered":offered,"received":sum(counts.values()),
              "accepted":max(0,after_m.get("accepted",0)-before_m.get("accepted",0)),
              "rejected":sum(v for k,v in counts.items() if not k.isdigit() or not 200 <= int(k) < 300),
              "forwarded":max(0,after_c-before_c),"completed":len(records),"status_counts":dict(sorted(counts.items())),
              "duration_seconds":round(elapsed,3),"offer_duration_seconds":round(dispatch_span,3),
              "offered_rps":round(offered/dispatch_span,2) if dispatch_span>0 else 0,
              "completed_rps":round(offered/elapsed,2) if elapsed else 0,
              "target_rps":round(offered_rps,2),"workers":args.workers,"latency_ms":{"average":round(mean(latencies),2) if latencies else 0,
              "min":min(latencies,default=0),"max":max(latencies,default=0),"median":round(median(latencies),2) if latencies else 0,
              "p95":percentile(latencies,.95),"p99":percentile(latencies,.99)},"request_errors":sum(bool(r["error"]) for r in records),
              "core_failure_scenario":args.failure,"records":records}
    report_dir = PROJECT_ROOT/"data"/"reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    stem = f"phase6-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{run_id[:8]}"
    json_path, csv_path = report_dir/(stem+".json"), report_dir/(stem+".csv")
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer=csv.DictWriter(handle, fieldnames=["index","status","latency_ms","dispatch_offset_seconds","invalid","error"]); writer.writeheader(); writer.writerows(records)
    print(json.dumps({k:v for k,v in report.items() if k != "records"}, indent=2))
    print(f"JSON report: {json_path}\nCSV report:  {csv_path}")
    return 0 if report["request_errors"] == 0 else 1


if __name__ == "__main__": raise SystemExit(main())

"""Bounded in-process HTTP and Core telemetry for the academic prototype."""
from __future__ import annotations

import threading
import time
from collections import Counter, defaultdict, deque


class Monitor:
    def __init__(self, sample_limit: int = 20_000) -> None:
        self._lock = threading.RLock()
        self._samples = deque(maxlen=sample_limit)
        self._requests = Counter()
        self._partners = defaultdict(Counter)
        self._timeline = deque(maxlen=sample_limit)
        self._core = Counter()
        self._core_latency = deque(maxlen=sample_limit)

    def request(self, status: int, duration_ms: float, partner: str | None, path: str) -> None:
        now = time.time()
        with self._lock:
            key = str(status)
            self._requests["completed"] += 1
            self._requests[f"http_{key}"] += 1
            self._requests["2xx" if 200 <= status < 300 else "4xx" if 400 <= status < 500 else "5xx" if status >= 500 else "other"] += 1
            if status == 429: self._requests["429"] += 1
            if status == 503: self._requests["503"] += 1
            if path == "/quotes/auto": self._requests["quotes_received"] += 1
            self._samples.append(duration_ms)
            self._timeline.append(now)
            if partner:
                self._partners[partner][key] += 1
                self._partners[partner]["requests"] += 1

    def core_call(self, duration_ms: float, outcome: str) -> None:
        with self._lock:
            self._core["calls"] += 1
            self._core[outcome] += 1
            self._core_latency.append(duration_ms)

    def gateway_decision(self, decision: str) -> None:
        with self._lock: self._requests[decision] += 1

    @staticmethod
    def _summary(values: list[float]) -> dict:
        if not values: return {"count": 0, "min_ms": 0, "max_ms": 0, "average_ms": 0, "median_ms": 0, "p95_ms": 0, "p99_ms": 0}
        ordered = sorted(values)
        def percentile(p): return round(ordered[min(len(ordered)-1, int((len(ordered)-1)*p))], 2)
        return {"count": len(values), "min_ms": round(ordered[0], 2), "max_ms": round(ordered[-1], 2),
                "average_ms": round(sum(values)/len(values), 2), "median_ms": percentile(.5), "p95_ms": percentile(.95), "p99_ms": percentile(.99)}

    def snapshot(self) -> dict:
        now = time.time()
        with self._lock:
            timeline = [t for t in self._timeline if t >= now - 60]
            by_minute = Counter(time.strftime("%Y-%m-%dT%H:%M", time.gmtime(t)) for t in self._timeline)
            return {"requests": dict(self._requests), "latency": self._summary(list(self._samples)),
                    "rps_last_60s": round(len(timeline)/60, 2), "rpm_last_60s": len(timeline),
                    "requests_per_minute": dict(sorted(by_minute.items())),
                    "partners": {k: dict(v) for k, v in self._partners.items()},
                    "core": {"counts": dict(self._core), "latency": self._summary(list(self._core_latency))}}

    def reset(self) -> None:
        with self._lock:
            self._samples.clear(); self._requests.clear(); self._partners.clear(); self._timeline.clear(); self._core.clear(); self._core_latency.clear()


monitor = Monitor()

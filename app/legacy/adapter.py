"""Isolate the Gateway from Core transport and apply timeout/circuit policies."""

import asyncio
import logging
import threading
import time

from app.core.config import settings
from app.legacy.simulated_core import SimulatedLegacyCore

logger = logging.getLogger("gateway.core")


class CoreUnavailable(Exception):
    """Raised when the simulated Core cannot safely accept a request."""


class CircuitBreaker:
    """Small process-local breaker with closed, open and single-probe half-open states."""

    def __init__(self) -> None:
        self.failures = 0
        self.opened_at = 0.0
        self.state = "closed"
        self._probe_in_flight = False
        self._lock = threading.Lock()

    def before_call(self) -> None:
        with self._lock:
            if self.state == "open":
                if time.monotonic() - self.opened_at < settings.circuit_recovery_seconds:
                    raise CoreUnavailable("Circuit breaker is open")
                self.state = "half-open"

            if self.state == "half-open":
                if self._probe_in_flight:
                    raise CoreUnavailable("Circuit breaker recovery probe is in progress")
                self._probe_in_flight = True

    def success(self) -> None:
        with self._lock:
            self.failures = 0
            self.state = "closed"
            self._probe_in_flight = False

    def failure(self) -> None:
        with self._lock:
            self.failures += 1
            self._probe_in_flight = False
            if self.failures >= settings.circuit_failure_threshold:
                self.state = "open"
                self.opened_at = time.monotonic()


class CoreAdapter:
    """Map normalized quote requests to a bounded Core call, without blind retries."""

    def __init__(self, core=None) -> None:
        self.core = core or SimulatedLegacyCore()
        self.breaker = CircuitBreaker()
        self.forwarded = 0
        self._concurrency = asyncio.Semaphore(settings.core_max_concurrency)

    async def create_quote(self, internal: dict, correlation_id: str = "-") -> dict:
        self.breaker.before_call()
        queued_at = time.perf_counter()
        acquired = False
        from app.services.monitoring import monitor

        try:
            try:
                await asyncio.wait_for(
                    self._concurrency.acquire(),
                    timeout=settings.core_request_timeout_seconds,
                )
                acquired = True
            except TimeoutError as exc:
                queue_time_ms = (time.perf_counter() - queued_at) * 1000
                monitor.core_call(queue_time_ms, "overloaded")
                self.breaker.failure()
                raise CoreUnavailable("Core concurrency limit reached") from exc

            self.forwarded += 1
            started = time.perf_counter()
            result = await asyncio.wait_for(
                asyncio.to_thread(self.core.calculate_quote, internal),
                timeout=settings.core_request_timeout_seconds,
            )
            call_time_ms = (time.perf_counter() - started) * 1000
            monitor.core_call(call_time_ms, "success")
            self.breaker.success()
            return result
        except (TimeoutError, ConnectionError, OSError) as exc:
            self.breaker.failure()
            if "started" in locals():
                call_time_ms = (time.perf_counter() - started) * 1000
                outcome = "timeout" if isinstance(exc, TimeoutError) else "failure"
                monitor.core_call(call_time_ms, outcome)
            logger.warning(
                "core_failure correlation_id=%s error=%s",
                correlation_id,
                type(exc).__name__,
            )
            raise CoreUnavailable(type(exc).__name__) from exc
        finally:
            if acquired:
                self._concurrency.release()


core_adapter = CoreAdapter()

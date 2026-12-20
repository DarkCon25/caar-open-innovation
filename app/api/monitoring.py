"""Admin-only monitoring and controlled local failure simulation endpoints."""
from enum import Enum
import asyncio
import os
import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from app.api.compliance import require_admin
from app.core.config import PROJECT_ROOT, settings
from app.legacy.adapter import core_adapter
from app.services.monitoring import monitor

router = APIRouter(prefix="/internal", tags=["internal-monitoring"], dependencies=[Depends(require_admin)])


@router.get("/metrics")
def get_metrics():
    """Return bounded HTTP, partner, latency, and Core metrics."""
    return {"monitoring": monitor.snapshot(), "gateway": __import__("app.services.gateway", fromlist=["metrics"]).metrics(),
            "core": {"breaker_state": core_adapter.breaker.state, "forwarded": core_adapter.forwarded,
                     "mode": settings.simulated_core_mode, "max_concurrency": settings.core_max_concurrency}}


@router.get("/health")
def internal_health():
    return {"status": "ok", "core_mode": settings.simulated_core_mode,
            "breaker_state": core_adapter.breaker.state}


class CoreMode(str, Enum):
    available = "available"
    slow = "slow"
    unavailable = "unavailable"


@router.put("/simulation/core-mode")
def set_core_mode(mode: CoreMode):
    """Enable a controlled simulated Core failure; restricted to development."""
    if settings.app_env.lower() not in {"development", "test"}:
        raise HTTPException(403, "Core simulation controls are disabled outside development/test")
    settings.simulated_core_mode = mode.value
    return {"core_mode": settings.simulated_core_mode, "breaker_state": core_adapter.breaker.state}


@router.post("/simulation/traffic")
async def run_traffic_scenario(scenario: str, request: Request):
    """Run the project's real HTTP traffic generator against this instance."""
    scenarios = {
        "normal": (30, 10, 4),
        "heavy": (300, 15, 24),
        "10k": (10_000, 60, 64),
    }
    if scenario not in scenarios:
        raise HTTPException(422, "Scenario must be normal, heavy, or 10k")
    count, duration, workers = scenarios[scenario]
    script = PROJECT_ROOT / "scripts" / "simulate_traffic.py"
    child_env = os.environ.copy()
    child_env["PYTHONPATH"] = str(PROJECT_ROOT) + os.pathsep + child_env.get("PYTHONPATH", "")
    process = await asyncio.create_subprocess_exec(
        sys.executable, str(script), "--base-url", str(request.base_url).rstrip("/"),
        "--count", str(count), "--duration", str(duration), "--workers", str(workers),
        "--partner", "ouedkniss",
        "--distribution", "valid", "--failure", "none",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        cwd=str(PROJECT_ROOT), env=child_env,
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=duration + 120)
    except asyncio.TimeoutError:
        process.kill()
        await process.communicate()
        raise HTTPException(504, "Traffic simulation exceeded its execution time")
    if process.returncode:
        raise HTTPException(502, "Traffic simulation failed: " + stderr.decode(errors="replace")[-1000:])
    import json
    lines = stdout.decode(errors="replace").splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip().startswith("{")), None)
    if start is None:
        return {"output": stdout.decode(errors="replace")[-3000:]}
    # Script emits one JSON summary followed by report paths.
    summary_lines = []
    for line in lines[start:]:
        if line.startswith("JSON report:"):
            break
        summary_lines.append(line)
    return {"scenario": scenario, "summary": json.loads("\n".join(summary_lines)),
            "report": "A JSON and CSV report was saved under data/reports."}


@router.get("/reports/{filename}")
def download_report(filename: str):
    if Path(filename).name != filename or not filename.endswith((".json", ".csv")):
        raise HTTPException(400, "Invalid report name")
    path = (PROJECT_ROOT / "data" / "reports" / filename).resolve()
    if not path.is_relative_to((PROJECT_ROOT / "data" / "reports").resolve()) or not path.is_file():
        raise HTTPException(404, "Report not found")
    return FileResponse(path, filename=filename)

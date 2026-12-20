"""Operational Gateway snapshot and bounded Ouedkniss quota demonstration."""
from collections import deque

from fastapi import APIRouter, Depends, HTTPException, Security

from app.api.compliance import require_admin
from app.api.security import require_quote_partner
from app.core.config import settings
from app.legacy.adapter import CoreUnavailable, core_adapter
from app.services.gateway import check_quota, event, metrics, partner_data, recent_events

router = APIRouter(tags=["api-gateway"])


@router.get("/api/gateway/status")
def gateway_status(_admin=Depends(require_admin)):
    core_status = "unavailable" if core_adapter.breaker.state == "open" or settings.simulated_core_mode == "unavailable" else "available"
    return {"status":"operational", "coreStatus":core_status, "circuitBreaker":core_adapter.breaker.state, "requests":metrics(), "partners":partner_data(), "recentEvents":recent_events()}


@router.get("/api/gateway/partners")
def registered_partners(_admin=Depends(require_admin)):
    return partner_data()


@router.post("/api/gateway/demo/traffic", summary="Run bounded 10,000-attempt Ouedkniss quota scenario")
async def demo_traffic(partner=Security(require_quote_partner, scopes=["quote:write"])):
    if partner.partner_id != "digital-platforms":
        raise HTTPException(403, "This demonstration is reserved for the Ouedkniss simulated partner")
    demo_window: deque[float] = deque()
    accepted = rejected = forwarded = 0
    internal = {"coverage":"TIERS", "vehicle":{"registration_year":2022,"brand":"Renault","model":"Clio","fiscal_power":6}, "driver":{"birth_date":"1998-05-10","license_date":"2018-06-15","wilaya":"Annaba"}}
    for _ in range(10_000):
        allowed, _retry = check_quota(partner, window=demo_window)
        if not allowed:
            rejected += 1
            continue
        accepted += 1
        try:
            await core_adapter.create_quote(internal)
            forwarded += 1
        except CoreUnavailable:
            event("core_failure", partner_id=partner.partner_id, detail="Traffic scenario core unavailable")
            break
    event("traffic_scenario", partner_id=partner.partner_id, detail=f"10,000 attempts; {accepted} accepted; {rejected} quota rejected; {forwarded} forwarded")
    return {"attempts":10_000, "accepted":accepted, "rejected429":rejected, "forwardedToCore":forwarded, "coreForwardedTotal":core_adapter.forwarded, "quota":partner.limit, "windowSeconds":settings.rate_limit_window_seconds, "note":"Bounded in-process demonstration, not 10,000 external network connections."}

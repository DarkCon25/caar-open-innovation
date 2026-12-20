"""Server-rendered website routes."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.core.config import PROJECT_ROOT, settings
from app.services.flow_matrix import get_flow_matrix
from app.services.gateway import metrics, partner_data, recent_events
from app.services.monitoring import monitor
from app.legacy.adapter import core_adapter
from app.api.compliance import compliance_dashboard
from app.database.database import SessionLocal
from app.database.models import (EcosystemPartnerRecord, PartnerCredential, SecurityEvent, ProcessingLog,
                                 QuoteRecord, GarageOrderRecord)
from sqlalchemy import func, select


router = APIRouter(tags=["website"])
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "app" / "templates"))


def _partner_directory() -> tuple[list[dict], int]:
    """Build partner cards from persisted directory, credentials and transactions."""
    from app.database.database import initialize_database

    initialize_database()
    with SessionLocal() as db:
        partners = db.scalars(
            select(EcosystemPartnerRecord).order_by(EcosystemPartnerRecord.display_order)
        ).all()
        credentials = {row.partner_id: row for row in db.scalars(select(PartnerCredential)).all()}
        activity_rows = db.execute(
            select(
                ProcessingLog.partner_id,
                func.count(ProcessingLog.id),
                func.max(ProcessingLog.occurred_at),
            ).where(ProcessingLog.partner_id.is_not(None)).group_by(ProcessingLog.partner_id)
        ).all()
        activity = {partner_id: (count, last) for partner_id, count, last in activity_rows}
        cards = []
        for partner in partners:
            credential = credentials.get(partner.partner_id)
            count, last = activity.get(partner.partner_id, (0, None))
            cards.append({
                "partner": partner,
                "state": {
                    "active": bool(credential and credential.active and not credential.revoked),
                    "scopes": partner.scopes or [],
                    "requests": count,
                    "lastActivity": last.isoformat() if last else None,
                },
            })
    return cards, sum(1 for card in cards if card["state"]["active"])


@router.get("/", response_class=HTMLResponse, name="dashboard")
def dashboard(request: Request) -> HTMLResponse:
    """Render current Gateway, Core and partner activity."""
    snap = monitor.snapshot()
    partner_cards, partner_count = _partner_directory()
    with SessionLocal() as db:
        events = db.scalars(select(SecurityEvent).order_by(SecurityEvent.occurred_at.desc()).limit(6)).all()
        logs = db.scalars(select(ProcessingLog).order_by(ProcessingLog.occurred_at.desc()).limit(6)).all()
        quote_count = db.scalar(select(func.count(QuoteRecord.quote_id))) or 0
        garage_order_count = db.scalar(select(func.count(GarageOrderRecord.declaration_id))) or 0

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "app_name": settings.app_name,
            "app_version": settings.app_version,
            "environment": settings.app_env,
            "active_page": "dashboard",
            "monitoring": snap,
            "metrics": metrics(),
            "partner_count": partner_count,
            "partners": [item["partner"] for item in partner_cards],
            "events": events,
            "transactions": logs,
            "quote_count": quote_count,
            "garage_order_count": garage_order_count,
            "core_status": "unavailable" if core_adapter.breaker.state == "open" or settings.simulated_core_mode == "unavailable" else "available",
            "breaker_state": core_adapter.breaker.state,
        },
    )


@router.get("/ecosystem", response_class=HTMLResponse, name="ecosystem")
def ecosystem_page(request: Request) -> HTMLResponse:
    """Render live partner status and service access for the ecosystem."""
    partner_cards, partner_count = _partner_directory()
    return templates.TemplateResponse(
        request=request,
        name="ecosystem.html",
        context={
            "app_name": settings.app_name,
            "app_version": settings.app_version,
            "environment": settings.app_env,
            "active_page": "ecosystem",
            "partner_cards": partner_cards,
            "partner_count": partner_count,
        },
    )


@router.get("/flows", response_class=HTMLResponse, name="flow_matrix")
def flow_matrix_page(request: Request) -> HTMLResponse:
    """Render the four workshop flows and their integration details."""

    return templates.TemplateResponse(
        request=request,
        name="flow_matrix.html",
        context={
            "app_name": settings.app_name,
            "app_version": settings.app_version,
            "environment": settings.app_env,
            "active_page": "flows",
            "flows": get_flow_matrix(),
        },
    )


@router.get("/gateway", response_class=HTMLResponse, name="gateway_dashboard")
def gateway_dashboard(request: Request) -> HTMLResponse:
    """Render local-only live telemetry; remote dashboard access is denied."""
    client_host = request.client.host if request.client else ""
    if client_host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(403, "The live Gateway dashboard is available from localhost only")
    counts = metrics()
    with SessionLocal() as db:
        request_history = db.scalars(select(ProcessingLog).order_by(ProcessingLog.occurred_at.desc()).limit(10)).all()
    return templates.TemplateResponse(request=request, name="gateway_dashboard.html", context={
        "app_name":settings.app_name, "app_version":settings.app_version, "environment":settings.app_env,
        "active_page":"gateway", "partners":partner_data(), "events":recent_events(), "metrics":counts,
        "core_status":"unavailable" if core_adapter.breaker.state == "open" or settings.simulated_core_mode == "unavailable" else "available",
        "breaker_state":core_adapter.breaker.state,
        "monitoring":monitor.snapshot(),
        "request_history":request_history,
    })


@router.get("/partners", response_class=HTMLResponse, name="partners")
def partners_page(request: Request) -> HTMLResponse:
    cards, _ = _partner_directory()
    return templates.TemplateResponse(request=request, name="partners.html", context={
        "app_name": settings.app_name, "app_version": settings.app_version, "environment": settings.app_env,
        "active_page": "partners", "partner_cards": cards,
    })


@router.get("/audit", response_class=HTMLResponse, name="audit")
def audit_page(request: Request, partner_id: str | None = None) -> HTMLResponse:
    from app.database.models import ProcessingLog
    client_host = request.client.host if request.client else ""
    if client_host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(403, "The audit page is available from localhost only")
    cards, _ = _partner_directory()
    event_query = select(SecurityEvent).order_by(SecurityEvent.occurred_at.desc())
    log_query = select(ProcessingLog).order_by(ProcessingLog.occurred_at.desc())
    if partner_id:
        event_query = event_query.where(SecurityEvent.partner_id == partner_id)
        log_query = log_query.where(ProcessingLog.partner_id == partner_id)
    with SessionLocal() as db:
        events = db.scalars(event_query.limit(150)).all()
        logs = db.scalars(log_query.limit(150)).all()
    return templates.TemplateResponse(request=request, name="audit.html", context={
        "app_name": settings.app_name, "app_version": settings.app_version, "environment": settings.app_env,
        "active_page": "audit", "events": events, "transactions": logs,
        "partners": [item["partner"] for item in cards], "selected_partner_id": partner_id or "",
    })


@router.get("/monitoring", response_class=HTMLResponse, name="monitoring")
def monitoring_page(request: Request) -> HTMLResponse:
    client_host = request.client.host if request.client else ""
    if client_host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(403, "The monitoring page is available from localhost only")
    snap = monitor.snapshot()
    return templates.TemplateResponse(request=request, name="monitoring.html", context={
        "app_name": settings.app_name, "app_version": settings.app_version, "environment": settings.app_env,
        "active_page": "monitoring", "monitoring": snap,
        "core_status": settings.simulated_core_mode, "breaker_state": core_adapter.breaker.state,
    })


@router.get("/security", response_class=HTMLResponse, name="security_dashboard")
def security_dashboard(request: Request) -> HTMLResponse:
    """Render security and compliance records queried from the application database."""
    client_host = request.client.host if request.client else ""
    if client_host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(403, "The security dashboard is available from localhost only")
    from app.database.database import SessionLocal
    from app.database.models import (BreachIncident, ConsentRecord, DPIARecord, ProcessingActivity,
                                     ProcessingLog, SecurityEvent, TransferAssessment)
    from sqlalchemy import select
    from app.services.privacy import breach_deadline
    with SessionLocal() as db:
        data = compliance_dashboard(db)
        data["breach_rows"] = [{"item": row, "deadline": breach_deadline(row)} for row in data["breaches"]]
        data["app_name"] = settings.app_name; data["app_version"] = settings.app_version
        data["environment"] = settings.app_env; data["active_page"] = "security"
        return templates.TemplateResponse(request=request, name="security.html", context=data)

"""REST/JSON endpoints for the four Phase 3 Open Innovation flows."""

import logging

from fastapi import APIRouter, HTTPException, Request, Response, Security, UploadFile, File, Form

from app.schemas.flows import (
    DamageAssessmentRequest,
    DamageAssessmentResponse,
    GarageClaimRequest,
    GarageClaimResponse,
    OpenInnovationFlow,
    QuoteRequest,
    QuoteResponse,
    TelematicsRecord,
    TelematicsRequest,
    ExpertReportRequest,
)
from app.services.flow_matrix import get_flow_detail, get_flow_matrix
from app.services.damage_assessment import damage_provider
from app.services.garage import garage_service
from app.services.telematics import telematics_service
from app.api.security import (
    ApiError,
    require_claim_partner,
    require_damage_partner,
    require_quote_partner,
    require_telematics_partner,
    require_expert_partner,
)
from app.legacy.adapter import CoreUnavailable, core_adapter
from app.services.transformation import to_core_quote, to_public_quote
from app.services.gateway import event


logger = logging.getLogger(__name__)
router = APIRouter(tags=["open-innovation-flows"])


@router.post("/api/integrations/expert-reports", status_code=202, summary="Receive a simulated automotive expert report")
def submit_expert_report(payload: ExpertReportRequest, request: Request,
                         _partner=Security(require_expert_partner, scopes=["expert:write"])):
    from uuid import uuid4
    from app.services.privacy import record_processing
    result = {"reportId": str(uuid4()), **payload.model_dump(by_alias=True),
              "status": "received", "simulated": True}
    record_processing("expert-report", "expert_report_submission", "Receive technical vehicle assessment", _partner.partner_id,
                      getattr(request.state, "correlation_id", None))
    return result


@router.post("/api/integrations/damage-image", summary="Run a simulated assessment on an uploaded image")
async def assess_uploaded_damage(
    image: UploadFile = File(...), claim_reference: str = Form(...),
    _partner=Security(require_damage_partner, scopes=["damage:read"]),
):
    if image.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(400, "Upload a JPEG, PNG, or WebP image")
    content = await image.read(5 * 1024 * 1024 + 1)
    if not content or len(content) > 5 * 1024 * 1024:
        raise HTTPException(400, "Image must be between 1 byte and 5 MB")
    valid_signature = (
        image.content_type == "image/png" and content.startswith(b"\x89PNG\r\n\x1a\n")
        or image.content_type == "image/jpeg" and content.startswith(b"\xff\xd8\xff")
        or image.content_type == "image/webp" and content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    )
    if not valid_signature:
        raise HTTPException(400, "The uploaded file content does not match its image type")
    payload = DamageAssessmentRequest(
        claimReference=claim_reference,
        damagePhotographs=[{"reference": image.filename or "uploaded-image", "mediaType": image.content_type}],
        claimInformation={"source": "uploaded academic sample"},
    )
    result = damage_provider.assess(payload)
    from app.services.privacy import record_processing
    record_processing("damage-assessment", "damage_assessment", "Assess uploaded image (simulation; image not retained)", _partner.partner_id, None)
    return result.model_dump(by_alias=True)

@router.get("/api/flows", response_model=list[OpenInnovationFlow], summary="List the four Slide 6 flows")
def flow_matrix() -> tuple[OpenInnovationFlow, ...]:
    return get_flow_matrix()


@router.get(
    "/api/flows/{flow_id}",
    response_model=OpenInnovationFlow,
    summary="Get one flow detail",
    responses={404: {"model": ApiError, "description": "No flow exists with this identifier."}},
)
def flow_detail(flow_id: str) -> OpenInnovationFlow:
    flow = get_flow_detail(flow_id)
    if flow is None:
        raise HTTPException(status_code=404, detail="Open Innovation flow not found")
    return flow


@router.post(
    "/api/integrations/damage-assessments",
    response_model=DamageAssessmentResponse,
    status_code=200,
    summary="Request a simulated InsurTech damage assessment",
)
def assess_damage(payload: DamageAssessmentRequest, _partner=Security(require_damage_partner, scopes=["damage:read"])) -> DamageAssessmentResponse:
    result = damage_provider.assess(payload)
    from app.services.privacy import record_processing
    record_processing("damage-assessment", "damage_assessment", "Assess supplied damage image references", _partner.partner_id, None)
    return result


@router.post(
    "/api/integrations/telematics",
    response_model=TelematicsRecord,
    status_code=202,
    summary="Ingest a simulated telematics record asynchronously",
)
async def ingest_telematics(payload: TelematicsRequest, _partner=Security(require_telematics_partner, scopes=["telematics:write"])) -> TelematicsRecord:
    result = await telematics_service.ingest(payload)
    from app.services.privacy import record_processing
    record_processing("telematics", "telematics_ingestion", "Receive driving indicators", _partner.partner_id, None)
    return result


@router.post(
    "/quotes/auto",
    response_model=QuoteResponse,
    summary="Create an illustrative automobile quotation",
    description=("Slide 7 contract: v1.0.0, REST/JSON, OAuth2 scope quote:write. "
                 "Quotes pass through the Gateway and an academic simulated Core."),
    openapi_extra={"x-api-version": "v1.0.0", "x-gateway-security-enforced": True},
    responses={
        200: {
            "description": "Illustrative successful quote; not a real CAAR offer.",
            "headers": {"X-Prototype-Result": {"schema": {"type": "string", "enum": ["simulated"]}}},
            "content": {
                "application/json": {
                    "example": {
                        "quoteId": "550e8400-e29b-41d4-a716-446655440000",
                        "annualPremium": 45000.00,
                        "currency": "DZD",
                        "validUntil": "2026-12-31T23:59:59Z",
                        "subscriptionUrl": "https://example.com/subscription/550e8400-e29b-41d4-a716-446655440000",
                    }
                }
            },
        },
        400: {"model": ApiError, "description": "Invalid business request, such as unsupported coverage or missing required fields."},
        401: {
            "description": "Missing or invalid OAuth2 token.",
            "content": {"application/json": {"example": {"detail": "Missing or invalid bearer token"}}},
        },
        403: {
            "description": "Valid token lacks quote:write.",
            "content": {"application/json": {"example": {"detail": "Insufficient scope: quote:write required"}}},
        },
        429: {
            "description": "Partner quota exceeded.",
            "headers": {"Retry-After": {"description": "Seconds before retrying", "schema": {"type": "integer", "example": 60}}},
            "content": {"application/json": {"example": {"detail": "Quota exceeded"}}},
        },
        422: {"model": ApiError, "description": "Malformed JSON or request fields with invalid data types."},
        500: {"model": ApiError, "description": "Unexpected internal error; sensitive details are not returned."},
        503: {"model": ApiError, "description": "Simulated Core unavailable, timed out, or circuit breaker open."},
    },
)
async def create_auto_quote(
    payload: QuoteRequest,
    request: Request,
    response: Response,
    partner=Security(require_quote_partner, scopes=["quote:write"]),
) -> QuoteResponse:
    """Validate, transform, authorize, quota-check, and forward an auto quote."""
    response.headers["X-API-Version"] = "v1.0.0"
    response.headers["X-Prototype-Result"] = "simulated"
    try:
        result = await core_adapter.create_quote(to_core_quote(payload), getattr(getattr(request, "state", None), "correlation_id", "-"))
    except CoreUnavailable as exc:
        event("core_failure", partner_id=partner.partner_id, detail=str(exc))
        raise HTTPException(503, "Quote Core temporarily unavailable", headers={"Retry-After":"5"}) from exc
    public_result = to_public_quote(result)
    from app.services.transactions import save_quote_transaction, TransactionPersistenceError
    correlation_id = getattr(request.state, "correlation_id", None)
    try:
        save_quote_transaction(partner.partner_id, payload, public_result, correlation_id)
    except TransactionPersistenceError as exc:
        raise HTTPException(503, "Quote calculated but could not be recorded", headers={"Retry-After": "5"}) from exc
    from app.services.gateway import _counters, _lock
    with _lock: _counters["requests_successful"] += 1
    event("quote_created", partner_id=partner.partner_id, detail=f"Quote {public_result.quote_id} created")
    return public_result


@router.post(
    "/api/garages/claim-declarations",
    response_model=GarageClaimResponse,
    status_code=202,
    summary="Dispatch a simulated CAAR claim declaration to a garage",
)
def declare_garage_claim(payload: GarageClaimRequest, request: Request, _partner=Security(require_claim_partner, scopes=["claim:write"])) -> GarageClaimResponse:
    from app.database.database import SessionLocal
    from app.database.models import PartnerCredential
    with SessionLocal() as db:
        credential = db.get(PartnerCredential, _partner.partner_id)
        expected_garage = credential.garage_id if credential and credential.active and not credential.revoked else None
    if not expected_garage or payload.garage_id != expected_garage:
        event("authorization_failure", partner_id=_partner.partner_id, detail="Garage tenant mismatch")
        raise HTTPException(403, "Garage identity does not match authenticated partner")
    result = garage_service.declare_claim(payload)
    from app.services.transactions import save_garage_transaction, TransactionPersistenceError
    correlation_id = getattr(request.state, "correlation_id", None)
    try:
        save_garage_transaction(_partner.partner_id, payload, result, correlation_id)
    except TransactionPersistenceError as exc:
        raise HTTPException(503, "Repair order could not be recorded", headers={"Retry-After": "5"}) from exc
    event("garage_order_received", partner_id=_partner.partner_id,
          detail=f"Repair order {payload.repair_order_reference} received")
    return result


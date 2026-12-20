"""OAuth2 client-credentials endpoint and reusable scoped Gateway dependency."""
import asyncio
import base64
import binascii
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.security import OAuth2
from fastapi.security.utils import get_authorization_scheme_param
from starlette.requests import HTTPConnection
from fastapi.openapi.models import OAuthFlowClientCredentials, OAuthFlows as OAuthFlowsModel
from pydantic import BaseModel

from app.services.gateway import event, issue_token, partner_for_client, validate_token, known_partner_id

router = APIRouter(tags=["gateway-security"])


class TokenResponse(BaseModel):
    """OAuth2 access token response shown by Swagger and API clients."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    scope: str


class ApiError(BaseModel):
    """Structured error response used by Gateway endpoints."""

    detail: str | list[dict]


class GatewayBearer(OAuth2):
    async def __call__(self, request: HTTPConnection) -> str | None:
        scheme, value = get_authorization_scheme_param(request.headers.get("Authorization"))
        return value if scheme.lower() == "bearer" else None


oauth2 = GatewayBearer(
    flows=OAuthFlowsModel(
        clientCredentials=OAuthFlowClientCredentials(
            tokenUrl="/oauth/token",
            scopes={
                "quote:write": "Create auto quotes",
                "claim:write": "Submit garage claims",
                "telematics:write": "Submit telematics data",
                "damage:read": "Use damage-assessment exchange",
                "expert:write": "Submit technical automotive reports",
            },
        )
    ),
    scheme_name="GatewayOAuth2",
    auto_error=False,
)


@router.post(
    "/oauth/token",
    response_model=TokenResponse,
    summary="Issue simulated OAuth2 client-credentials token",
    description="Exchange a simulated partner client ID and secret for a short-lived scoped JWT. Credentials are submitted as form fields and are never returned.",
    responses={
        401: {"model": ApiError, "description": "Invalid client credentials or unsupported grant."},
        422: {"model": ApiError, "description": "Missing or invalid form fields."},
        500: {"model": ApiError, "description": "Unexpected server error."},
    },
)
async def token_endpoint(
    request: Request,
    grant_type: str = Form(..., description="Must be client_credentials"),
    client_id: str = Form(default="", description="Optional when client authentication uses HTTP Basic"),
    client_secret: str = Form(default="", description="Optional when client authentication uses HTTP Basic"),
    scope: str = Form(default="", description="Optional requested scopes; issued scopes remain bounded by partner configuration"),
):
    # Swagger UI's OAuth2 client-credentials flow uses client_secret_basic:
    # credentials are in Authorization: Basic, while grant_type is form data.
    # Keep form credentials supported for the platform's internal API tester.
    scheme, encoded_credentials = get_authorization_scheme_param(request.headers.get("Authorization"))
    if scheme.lower() == "basic" and encoded_credentials:
        try:
            decoded = base64.b64decode(encoded_credentials, validate=True).decode("utf-8")
            basic_client_id, separator, basic_client_secret = decoded.partition(":")
        except (binascii.Error, UnicodeDecodeError):
            basic_client_id, separator, basic_client_secret = "", "", ""
        if separator:
            client_id, client_secret = basic_client_id, basic_client_secret
    partner = partner_for_client(client_id, client_secret) if grant_type == "client_credentials" else None
    if not partner:
        event("authentication_failure", partner_id=known_partner_id(client_id), detail="Invalid client credentials or grant")
        raise HTTPException(401, "Invalid client credentials")
    request.state.partner_id = partner.partner_id
    event("token_issued", partner_id=partner.partner_id, detail="Client-credentials grant")
    from app.core.config import settings
    return {"access_token": issue_token(partner), "token_type":"bearer", "expires_in":settings.access_token_ttl_seconds, "scope":" ".join(partner.scopes)}


def partner_scope(required_scope: str):
    """Build a dependency whose required permission is explicit at runtime."""

    async def dependency(request: Request, access_token: str | None = Depends(oauth2)):
        if not access_token:
            event("authentication_failure", detail=f"Missing bearer token on {request.url.path}")
            raise HTTPException(401, "Missing bearer token", headers={"WWW-Authenticate": "Bearer"})

        # Token validation includes an SQLAlchemy check for credential revocation.
        # Keep that synchronous SQLite work off the ASGI event loop under load.
        identity = await asyncio.to_thread(validate_token, access_token)
        if not identity:
            event("authentication_failure", detail=f"Invalid bearer token on {request.url.path}")
            raise HTTPException(401, "Invalid or expired bearer token", headers={"WWW-Authenticate": "Bearer"})

        partner, granted_scopes = identity
        if required_scope not in granted_scopes:
            event("authorization_failure", partner_id=partner.partner_id, detail="Required scope missing")
            raise HTTPException(
                403,
                f"Insufficient scope: {required_scope} required",
                headers={"WWW-Authenticate": f'Bearer scope="{required_scope}"'},
            )

        from app.services.gateway import check_quota

        allowed, retry = check_quota(partner)
        if not allowed:
            from app.services.monitoring import monitor
            monitor.gateway_decision("rejected_quota")
            event("rate_limit_violation", partner_id=partner.partner_id, detail="Partner quota exceeded")
            raise HTTPException(429, "Partner quota exceeded", headers={"Retry-After": str(retry)})

        request.state.partner_id = partner.partner_id
        from app.services.monitoring import monitor
        monitor.gateway_decision("accepted")
        event("partner_request", partner_id=partner.partner_id, detail=f"Protected endpoint {request.url.path}")
        return partner

    dependency.__name__ = f"require_{required_scope.replace(':', '_')}"
    return dependency


require_quote_partner = partner_scope("quote:write")
require_claim_partner = partner_scope("claim:write")
require_telematics_partner = partner_scope("telematics:write")
require_damage_partner = partner_scope("damage:read")
require_expert_partner = partner_scope("expert:write")



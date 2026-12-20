"""Academic API Gateway: partner credentials, JWT, quota, metrics and events."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone

from app.core.config import settings

log = logging.getLogger("gateway")


@dataclass(frozen=True)
class Partner:
    partner_id: str
    name: str
    client_id: str
    secret_hash: bytes
    scopes: tuple[str, ...]
    limit: int


def _secret_hash(secret: str) -> bytes:
    # Secrets are generated as 192-bit random values. A keyed digest avoids
    # keeping the submitted client secret in the partner registry in plaintext.
    if not secret or not settings.gateway_signing_secret:
        return b""
    return hmac.new(settings.gateway_signing_secret.encode(), secret.encode(), hashlib.sha256).digest()


def _partners() -> tuple[Partner, ...]:
    return (
        Partner("digital-platforms", "Ouedkniss", settings.ouedkniss_client_id, _secret_hash(settings.ouedkniss_client_secret), ("quote:write",), settings.ouedkniss_rate_limit_per_minute),
        Partner("banks", "Bank partner", settings.banks_client_id, _secret_hash(settings.banks_client_secret), ("quote:write",), settings.banks_rate_limit_per_minute),
        Partner("garages", "Garage network", settings.garage_client_id, _secret_hash(settings.garage_client_secret), ("claim:write",), settings.garage_rate_limit_per_minute),
        Partner("car-makers", "Telematics provider", settings.telematics_client_id, _secret_hash(settings.telematics_client_secret), ("telematics:write",), settings.telematics_rate_limit_per_minute),
        Partner("insurtech-startups", "InsurTech provider", settings.insurtech_client_id, _secret_hash(settings.insurtech_client_secret), ("damage:read",), settings.insurtech_rate_limit_per_minute),
        Partner("automotive-experts", "Automotive experts", settings.expert_client_id, _secret_hash(settings.expert_client_secret), ("expert:write",), settings.expert_rate_limit_per_minute),
    )


PARTNERS = _partners()
_by_client = {p.client_id: p for p in PARTNERS}
_by_id = {p.partner_id: p for p in PARTNERS}
_lock = threading.RLock()
_windows: dict[str, deque[float]] = defaultdict(deque)
_counters: dict[str, int] = defaultdict(int)
_events: deque[dict] = deque(maxlen=100)
_revoked: set[str] = set()
_disabled: set[str] = set()
_credential_versions: dict[str, int] = defaultdict(lambda: 1)
_event_times: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_rate_limit_audit_at: dict[str, float] = {}


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def event(kind: str, *, partner_id: str | None = None, detail: str = "") -> None:
    item = {"timestamp": datetime.now(timezone.utc).isoformat(), "type": kind,
            "partnerId": partner_id, "detail": detail[:180]}
    with _lock:
        _events.appendleft(item)
        _counters[kind] += 1
    # No credential, token or request body is accepted by this function.
    # Keep 429 log and database writes bounded to one event per partner/window.
    if kind != "rate_limit_violation":
        log.info("gateway_event=%s partner_id=%s detail=%s", kind, partner_id or "-", detail[:180])
    # Persist security metadata. Coalesce repetitive 429s for one partner within
    # the quota window so the audit trail remains useful under a traffic test.
    try:
        if kind == "rate_limit_violation":
            key = partner_id or "unknown"
            now = time.monotonic()
            with _lock:
                last_recorded = _rate_limit_audit_at.get(key)
                if last_recorded is not None and now - last_recorded < settings.rate_limit_window_seconds:
                    return
                _rate_limit_audit_at[key] = now
        from app.database.database import SessionLocal
        from app.database.models import SecurityEvent
        with SessionLocal() as db:
            db.add(SecurityEvent(event_type=kind, partner_id=partner_id, detail=detail[:180]))
            db.commit()
    except Exception:
        log.exception("security_event_persistence_failed type=%s", kind)
    if partner_id and kind in {"authentication_failure", "authorization_failure", "partner_request"}:
        now = time.monotonic()
        key = (partner_id, kind)
        times = _event_times[key]
        times.append(now)
        while times and times[0] < now - 60:
            times.popleft()
        threshold = settings.anomaly_failure_threshold if kind != "partner_request" else 100
        if len(times) == threshold and kind != "anomaly_alert":
            _record_anomaly(partner_id, f"threshold exceeded: {kind}")
        if kind == "partner_request" and "/claim-declarations" in detail and len(times) == 10:
            _record_anomaly(partner_id, "repeated access to sensitive garage claim endpoint")


def _record_anomaly(partner_id: str, detail: str) -> None:
    item = {"timestamp": datetime.now(timezone.utc).isoformat(), "type": "anomaly_alert", "partnerId": partner_id, "detail": detail[:180]}
    with _lock:
        _events.appendleft(item)
        _counters["anomaly_alert"] += 1
    try:
        from app.database.database import SessionLocal
        from app.database.models import SecurityEvent
        with SessionLocal() as db:
            db.add(SecurityEvent(event_type="anomaly_alert", partner_id=partner_id, detail=detail[:180]))
            db.commit()
    except Exception:
        log.exception("anomaly_persistence_failed")


def recent_events() -> list[dict]:
    with _lock:
        return list(_events)


def metrics() -> dict[str, int]:
    with _lock:
        return dict(_counters)


def reset_state() -> None:
    with _lock:
        _windows.clear(); _counters.clear(); _events.clear(); _revoked.clear(); _disabled.clear(); _credential_versions.clear(); _event_times.clear(); _rate_limit_audit_at.clear()


def revoke_partner(partner_id: str) -> bool:
    if partner_id not in _by_id: return False
    persisted = _database_credential(partner_id)
    _revoked.add(partner_id); _credential_versions[partner_id] = max(_credential_versions[partner_id], persisted[2] if persisted else 1) + 1
    _persist_lifecycle(partner_id, revoked=True, version=_credential_versions[partner_id])
    event("partner_revoked", partner_id=partner_id, detail="Credential revoked")
    return True


def set_partner_active(partner_id: str, active: bool) -> bool:
    from app.services.ecosystem import get_partner
    if partner_id not in _by_id and get_partner(partner_id) is None: return False
    persisted = _database_credential(partner_id)
    _credential_versions[partner_id] = max(_credential_versions[partner_id], persisted[2] if persisted else 1) + 1
    (_disabled.discard if active else _disabled.add)(partner_id)
    _persist_lifecycle(partner_id, active=active, version=_credential_versions[partner_id])
    event("partner_activated" if active else "partner_disabled", partner_id=partner_id)
    return True


def rotate_partner_secret(partner_id: str, secret: str) -> bool:
    partner = _by_id.get(partner_id)
    if not partner or not secret or len(secret) < 24: return False
    replacement = Partner(partner.partner_id, partner.name, partner.client_id, _secret_hash(secret), partner.scopes, partner.limit)
    _by_id[partner_id] = replacement
    _by_client[partner.client_id] = replacement
    globals()["PARTNERS"] = tuple(replacement if p.partner_id == partner_id else p for p in PARTNERS)
    persisted = _database_credential(partner_id)
    _revoked.discard(partner_id); _credential_versions[partner_id] = max(_credential_versions[partner_id], persisted[2] if persisted else 1) + 1
    _persist_lifecycle(partner_id, revoked=False, version=_credential_versions[partner_id], secret_digest=replacement.secret_hash.hex())
    event("credential_rotated", partner_id=partner_id, detail="Secret rotated; prior tokens invalidated")
    return True


def _persist_lifecycle(partner_id: str, **values) -> None:
    try:
        from app.database.database import SessionLocal
        from app.database.models import PartnerCredential
        with SessionLocal() as db:
            row = db.get(PartnerCredential, partner_id)
            if row:
                if "active" in values: row.active = values["active"]
                if "revoked" in values: row.revoked = values["revoked"]
                if "version" in values: row.credential_version = values["version"]
                if "secret_digest" in values:
                    row.secret_digest = values["secret_digest"]
                    row.rotated_at = datetime.now(timezone.utc)
                db.commit()
    except Exception:
        log.exception("partner_lifecycle_persistence_failed partner_id=%s", partner_id)


def _database_credential(partner_id: str):
    try:
        from app.database.database import SessionLocal
        from app.database.models import PartnerCredential
        with SessionLocal() as db:
            row = db.get(PartnerCredential, partner_id)
            if row:
                return (row.active, row.revoked, row.credential_version, row.secret_digest, row.rotated_at)
    except Exception:
        pass
    return None


def partner_for_client(client_id: str, secret: str) -> Partner | None:
    partner = _by_client.get(client_id)
    if not partner or partner.partner_id in _revoked or partner.partner_id in _disabled or not partner.secret_hash or not settings.gateway_signing_secret:
        return None
    persisted = _database_credential(partner.partner_id)
    if persisted and (not persisted[0] or persisted[1] or _credential_expired(persisted[4])): return None
    expected = bytes.fromhex(persisted[3]) if persisted and persisted[3] else partner.secret_hash
    supplied = _secret_hash(secret)
    return partner if hmac.compare_digest(expected, supplied) else None


def _credential_expired(rotated_at) -> bool:
    if rotated_at is None: return False
    if rotated_at.tzinfo is None: rotated_at = rotated_at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - rotated_at).days >= settings.credential_rotation_days


def known_partner_id(client_id: str) -> str | None:
    partner = _by_client.get(client_id)
    return partner.partner_id if partner else None


def issue_token(partner: Partner) -> str:
    if not settings.gateway_signing_secret:
        raise RuntimeError("Gateway signing secret is not configured")
    now = int(time.time())
    persisted = _database_credential(partner.partner_id)
    credential_version = persisted[2] if persisted else _credential_versions[partner.partner_id]
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64(json.dumps({"sub": partner.partner_id, "scope": " ".join(partner.scopes),
                              "iat": now, "exp": now + settings.access_token_ttl_seconds, "cv": credential_version,
                              "iss": settings.gateway_issuer}, separators=(",", ":")).encode())
    signing_input = f"{header}.{payload}"
    signature = _b64(hmac.new(settings.gateway_signing_secret.encode(), signing_input.encode(), hashlib.sha256).digest())
    return f"{signing_input}.{signature}"


def validate_token(token: str) -> tuple[Partner, set[str]] | None:
    try:
        h, p, sig = token.split(".")
        header, claims = json.loads(_unb64(h)), json.loads(_unb64(p))
        message = f"{h}.{p}"
        expected = _b64(hmac.new(settings.gateway_signing_secret.encode(), message.encode(), hashlib.sha256).digest())
        if header != {"alg": "HS256", "typ": "JWT"} or not hmac.compare_digest(expected, sig): return None
        now = int(time.time())
        if claims.get("iss") != settings.gateway_issuer or int(claims["exp"]) <= now or int(claims["iat"]) > now + 30: return None
        partner = _by_id.get(claims.get("sub"))
        scopes = set(str(claims.get("scope", "")).split())
        persisted = _database_credential(partner.partner_id) if partner else None
        version = persisted[2] if persisted else _credential_versions[partner.partner_id] if partner else -1
        disabled = persisted is not None and (not persisted[0] or persisted[1] or _credential_expired(persisted[4]))
        if not partner or disabled or partner.partner_id in _revoked or partner.partner_id in _disabled or int(claims.get("cv", 1)) != version or not scopes.issubset(set(partner.scopes)): return None
        return partner, scopes
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def check_quota(partner: Partner, *, now: float | None = None, window: deque[float] | None = None) -> tuple[bool, int]:
    current = time.monotonic() if now is None else now
    with _lock:
        # Scenario runs receive a short-lived independent bucket so they cannot
        # erase or consume the actual partner's production-of-this-process quota.
        bucket = window if window is not None else _windows[partner.partner_id]
        cutoff = current - settings.rate_limit_window_seconds
        while bucket and bucket[0] <= cutoff: bucket.popleft()
        if len(bucket) >= partner.limit:
            retry = max(1, int(settings.rate_limit_window_seconds - (current - bucket[0]) + .999))
            _counters["requests_rejected"] += 1
            _counters["rate_limit_violations"] += 1
            _events.appendleft({"timestamp": datetime.now(timezone.utc).isoformat(), "type": "rate_limit_violation", "partnerId": partner.partner_id, "detail": "Partner quota exceeded"})
            return False, retry
        bucket.append(current)
        _counters["requests_total"] += 1
        return True, 0


def partner_data() -> list[dict]:
    from app.database.database import SessionLocal
    from app.database.models import PartnerCredential
    from app.services.ecosystem import get_partners
    from app.services.monitoring import monitor
    ecosystem = {partner.id: partner for partner in get_partners()}
    snapshot = monitor.snapshot().get("partners", {})
    with _lock:
        now = time.monotonic(); result = []
        configured = {p.partner_id: p for p in PARTNERS}
        for metadata in get_partners():
            p = configured.get(metadata.id)
            bucket = _windows[metadata.id]
            while bucket and bucket[0] <= now - settings.rate_limit_window_seconds: bucket.popleft()
            persisted = None
            try:
                with SessionLocal() as db:
                    persisted = db.get(PartnerCredential, metadata.id)
                    active = bool(persisted.active) and not bool(persisted.revoked) if persisted else True
            except Exception:
                active = metadata.id not in _disabled and metadata.id not in _revoked
            scopes = list(p.scopes) if p else []
            stats = snapshot.get(metadata.id, {})
            last_activity = next((e.get("timestamp") for e in recent_events() if e.get("partnerId") == metadata.id), None)
            result.append({"id": metadata.id, "name": metadata.name, "scopes": scopes,
                "limit": p.limit if p else 0, "used": len(bucket), "windowSeconds": settings.rate_limit_window_seconds,
                "active": active, "requests": stats.get("requests", 0), "lastActivity": last_activity,
                "direction": metadata.direction.value, "service": metadata.service,
                "category": metadata.category})
        return result

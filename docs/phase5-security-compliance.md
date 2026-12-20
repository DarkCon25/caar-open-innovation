# Phase 5 — Security, Risks and Legal Compliance

This is an academic CAAR architecture simulation. It is not connected to CAAR production systems and is not legal certification or a formal appointment of a Data Protection Officer (DPO).

## Risk and countermeasure matrix (workshop Slides 10–11)

| Risk / threat | Consequence | Implemented or demonstrated countermeasure |
|---|---|---|
| Garage client secret compromised | Fraudulent claims, cross-garage access, Core exposure | Client-specific `claim:write`; tenant binding to `garage-network-demo`; revocation, disable and rotation invalidate token versions; API Gateway is the only partner-facing route to Core. |
| Repeated credential guessing | Unauthorized access | Failed authentication metadata is counted over a configurable window; threshold creates a persisted alert. No single event blocks a partner. |
| Request burst or sensitive endpoint probing | Service abuse or claim misuse | Per-partner quota plus a threshold-based anomaly alert. Production blocking should use review and tuned thresholds, never one anomaly alone. |
| Partner data over-collection | Privacy exposure and unauthorized reuse | Separate minimization helper; quotation response contract remains unchanged; claim response does not return vehicle identifier or full claim data. Security events/logbook exclude request bodies, secrets and full tokens. |
| Consent withdrawn or legal basis missing | Unauthorized disclosure | A disclosure check requires a non-empty configured basis. When basis is `consent`, a matching partner/purpose/subject active consent reference is mandatory. Other bases require organizational policy review. |
| Uncontrolled retention | Longer exposure window | Configurable expiration timestamps, deletion/anonymization operation and metadata audit event. No universal retention duration is asserted; current examples are synthetic defaults. |
| High-risk processing | Unassessed impact on people | Simplified DPIA record with necessity, risks, safeguards, residual risks, recommendations and status. This checklist is not a substitute for the formal assessment required in context. |
| Overseas hosting or processor access | Unassessed cross-border transfer | Transfer assessment captures destination, recipient, purpose, categories, legal conditions, formalities and risk. Approval stays pending until all checks are populated. The law is not described as a blanket ban on every foreign transfer. |
| Personal-data breach | Delay in containment or notification | Incident record tracks detection/awareness, categories, affected activities, containment, processor notice and authority notice; dashboard calculates the 72-hour internal target and records a five-day deadline only when the special statutory scope applies. |

## Architecture and controls

```mermaid
flowchart LR
  Partner[External partner] -->|OAuth2 token + partner scope| Gateway[FastAPI API Gateway]
  Gateway -->|validated / transformed request| Adapter[Core Adapter]
  Adapter --> Core[Simulated Legacy Core]
  Gateway --> DB[(SQLite: partner lifecycle, processing register, logbook, consent, DPIA, transfers, incidents)]
  DB --> Dashboard[Jinja2 Security & Privacy dashboard]
  Gateway --> Events[Security event threshold monitor]
  Events --> DB
```

The garage mapping is stored on the authenticated partner credential in SQLite. `garageId` is required and must equal that credential's active tenant mapping; a missing mapping or mismatch fails closed with 403 and a metadata-only authorization event. Scope validation occurs before the route. Partner clients do not receive a Core network route. Network segmentation, mTLS/HMAC for high-risk operations, TLS termination, backup encryption, restoration drills and a managed secret store are production recommendations; this single-process local prototype does not implement those network controls.

Credential storage uses a keyed HMAC digest rather than plaintext secrets. A rotated secret is persisted as a digest and never returned; the credential version invalidates already issued tokens immediately. A 90-day rotation default reflects the professor's workshop recommendation and is configurable, not a statutory period. Admin lifecycle routes require `CAAR_SECURITY_ADMIN_TOKEN`; configure a private random value before using them. Partner scopes remain least-privilege: garages `claim:write`, quote partners `quote:write`, telematics `telematics:write`, InsurTech `damage:read`.

Anomaly event metadata contains partner ID, category, time and short safe detail only. The sample monitor alerts at configurable repeated-failure/request thresholds; it does not auto-suspend partners. Production thresholds need operational calibration, rate limiting at the edge, alert review and incident runbooks.

Data labels (`public`, `internal`, `personal_data`, `sensitive_operational`) are internal security handling labels only. They do not replace legal classification. The quote input still requires exact driver dates in the Phase 3 calculation contract; a separate minimization utility returns an age bracket and selected vehicle attributes when a downstream presentation does not need exact dates.

## Privacy and accountability workflows

- **Processing register:** controller, purpose, legal-basis field, processor/partner, data categories, recipient categories, retention, hosting/transfer note, security measures and status. The startup examples are explicitly marked synthetic and stored in SQLite.
- **Processing logbook:** operation, activity, timestamp, purpose, partner, correlation ID and outcome. It excludes bodies and direct identifiers. Security-event table is kept separate.
- **Consent:** records a hashed subject reference, partner, purpose, policy version, selected basis, timestamp and generated reference; withdrawal is timestamped. Consent is not presumed to be the only possible basis.
- **DPIA:** records required fields and assessment state, intended for high-risk cases. The UI identifies pending/completed records.
- **Incidents:** processor notice timestamp is recorded. Important scope limitation: the five-day rule in Article 45 bis 8 appears within the new Title V bis for processing to prevent/detect offenses, investigate, prosecute, and enforce penalties. This is not automatically a general deadline for ordinary insurance processing. The application calculates the five-day statutory deadline only for incidents explicitly marked `legal_scope=criminal_justice`; for its default insurance scenario it displays the five-day date as a legal-scope reference and asks for applicability review. A 72-hour target is a configurable internal service objective, not a statutory rule. The existing Article 43 of Law 18-07 has a separate notification rule scoped to certain processing over publicly accessible electronic communications networks by service providers; whether it applies to a real service requires legal review.
- **DPO responsibility:** dashboard states the organizational role to designate/notify and the simulation does not claim a real appointment.
- **Processor contracts:** operational agreements should cover instructions, purpose, confidentiality, security, subcontracting, retention/deletion, audit rights, incident notice and transfer conditions. These are contract-control examples, not verbatim quotations assigned wholesale to Article 39.

## Algerian legal references checked

1. [Official Gazette, Law 25-11 of 24 July 2025, French PDF](https://www.joradp.dz/FTP/jo-francais/2025/F2025048.PDF) (amends/supplements Law 18-07). Articles 41 bis and 41 bis 1 establish DPO designation/contact and duties; Articles 41 bis 2 and 41 bis 3 require processing registers/logbooks. Those sit in Title V. By contrast, Articles 45 bis 6–8 are in Title V bis, explicitly for criminal-justice-purpose processing; within that scope, Article 45 bis 6 describes high-risk impact study, and Article 45 bis 8 requires notice to the National Authority within five days and processor notice to controller once aware. These are not presented as general statutory duties for ordinary commercial insurance processing. Law 18-07 Article 43 separately addresses certain breaches in publicly accessible electronic communications network processing; applicability to any given insurer/service needs legal analysis.
2. [Official Gazette, Arabic version of Law 25-11](https://joradp.dz/FTP/jo-arabe/2025/A2025048.pdf).
3. Law 18-07 Article 39 addresses processor guarantees and processing under controller instructions/contract; Articles 44–45 address transfers and specified derogations. These provisions must be read together with subsequent amendments and applicable formalities. [Official Gazette, Law 18-07, French PDF](https://joradp.dz/FTP/jo-francais/2018/F2018034.pdf#page=10); the 2025 Official Gazette remains authoritative for the amendment.

This implementation models workflow controls only. It does not assess the lawfulness of a real CAAR operation, determine a legal basis, replace required filings/authorizations, or establish that any transfer or processing is compliant. Hosting the prototype locally in Algeria is a conservative project choice, not a universal legal mandate.

## API use

Read-only dashboard APIs: `GET /api/compliance/dashboard`, `/register`, `/logbook`, and `/breaches`. Mutations use `X-Security-Admin-Token` configured by `CAAR_SECURITY_ADMIN_TOKEN`; endpoints are listed under `/docs`.

Example Windows setup, using the project's shared Python package directory:

```powershell
$env:PYTHONPATH = 'D:\software\caar-python-packages'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
python -m pytest -q
```

Open `http://127.0.0.1:8000/security`. Never commit `.env` or admin/partner secrets.

## Workshop countermeasures that remain recommendations

Slides 10–11 also mention mTLS or HMAC for payment/IBAN operations, Core network IP-whitelisting, a 72-hour processor-to-controller contract target, locality/transfer authorization, a consent token on the quote flow, and an exportable flow register for the National Authority. This project has no payment or IBAN operation, no partner network connection, no contract enforcement, no hosting-location attestation, no ANPDP filing/export workflow, and no `consent_token` in the professor's fixed `QuoteRequest` contract. The separate disclosure check uses an admin-created consent reference and the database-backed processing register API; it is a simulated control path.

The quote contract retains `birthDate` and `licenseDate` as required by Slide 7 and sends its validated internal DTO to the in-process simulated Core. It does not implement a real partner disclosure of those fields. A separate partner disclosure workflow returns an age band and selected vehicle attributes. Therefore the workshop's “age bracket instead of exact birth date; no license number before subscription” recommendation is illustrated separately, not enforced as a transformation of `POST /quotes/auto`. The project must not claim that full data minimization is enforced throughout a real quote integration.

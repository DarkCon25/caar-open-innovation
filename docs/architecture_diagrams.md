# Final Architecture Diagrams

Diagrams use Mermaid, matching the existing Phase 3–5 documentation. They describe the academic simulation as implemented; all external participants and the Core are simulated.

## 1. High-level architecture

```mermaid
flowchart TB
  P[External digital partners] --> G[FastAPI API Gateway]
  G --> A[OAuth2 client credentials / JWT]
  A --> S[Scope authorization]
  S --> R[Partner quota and request validation]
  R --> T[Public-to-internal transformation]
  T --> CA[Core Adapter: timeout / circuit breaker / concurrency]
  CA --> C[Simulated CAAR Legacy Core]
  G --> DB[(SQLite: partner lifecycle and privacy workflows)]
  G --> M[Bounded process monitoring and structured logs]
  W[Jinja2 website] --> E[Ecosystem / Flow pages]
  W --> GD[Local-only Gateway and Security dashboards]
  GD --> M
  GD --> DB
```

## 2. Partner ecosystem

```mermaid
flowchart LR
  IS[InsurTech Startups] -->|Inbound: damage assessment| C[CAAR Keystone]
  CM[Car Makers] -->|Inbound: telematics| C
  AE[Automotive Experts] -->|Inbound: expert reports| C
  C -->|Outbound: repair orders| G[Garage Network]
  C -->|Outbound: insurance certificates| B[Banks]
  C -->|Outbound: instant quotes| D[Digital Platforms / Ouedkniss example]
  C --- R[Five strategic resources: customer base, claims history, pricing capability, insurance license, legacy information system]
  C --- GW[Gateway sets access rules; partners retain their specialist content]
```

## 3. Open Innovation flow diagram

```mermaid
flowchart LR
  IS[InsurTech] -->|1 Inbound: damage photo references / assessment| G[Gateway and adapters]
  CM[Car maker / telematics provider] -->|2 Inbound: driving indicators| G
  G --> C[Simulated Legacy Core]
  C -->|3 Outbound: quote response| OP[Ouedkniss / bank]
  C -->|4 Outbound: claim declaration / repair order| GR[Garage network]
```

## 4. API Gateway sequence

```mermaid
sequenceDiagram
  participant P as Partner
  participant G as FastAPI Gateway
  participant CA as Core Adapter
  participant C as Simulated Core
  P->>G: POST /oauth/token (client credentials)
  G-->>P: Signed JWT with scopes and expiry
  P->>G: POST /quotes/auto (JWT + QuoteRequest)
  G->>G: JWT, partner status, quote:write, quota, schema validation
  G->>CA: Transformed internal DTO + correlation ID
  CA->>C: Bounded quote call
  C-->>CA: Illustrative quote calculation
  CA-->>G: Normalized Core result
  G-->>P: 200 QuoteResponse (v1.0.0)
  Note over G: 401 invalid token; 403 scope; 400 invalid body; 429 quota + Retry-After
  Note over CA,C: Timeout / breaker returns 503; no automatic retry
```

## 5. Security and compliance

```mermaid
flowchart TB
  P[Partner] -->|Client credentials| O[Token endpoint]
  O --> J[Signed short-lived JWT]
  J --> G[Scope + quota + tenant checks]
  G -->|authorized processing metadata only| L[(SQLite processing register / logbook)]
  G -->|consent / recognized basis / minimization| D[Disclosure check]
  A[Admin token] -->|X-Security-Admin-Token| API[Protected compliance APIs]
  API --> L
  API --> I[Incidents / DPIA / transfer / retention workflows]
  I --> L
  G -->|no direct partner access| C[Simulated Core]
```

## 6. Monitoring and failure handling

```mermaid
flowchart LR
  P[Real local HTTP traffic simulator] --> G[Gateway request path]
  G --> Q{Partner quota?}
  Q -->|No| R[429 + Retry-After]
  Q -->|Yes| A[Core Adapter concurrency limit]
  A --> CB{Circuit breaker}
  CB -->|closed / probe| C[Simulated Core]
  C -->|success| OK[Quote response]
  C -->|timeout / unavailable| F[503; failure counter]
  F --> CB
  G --> M[Bounded metrics, request counters, structured logs]
  M --> D[Local dashboard / admin metrics endpoint]
  P --> O[Durable JSON and CSV run reports]
```

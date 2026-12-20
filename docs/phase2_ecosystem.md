# Phase 2 — Ecosystem Mapping

## Workshop basis: slides 3–5

Slide 3 describes the **Keystone** as the pivot player that provides key assets through standardized interfaces while controlling access rules. **Niche Players** are specialized contributors that do not control the central resource. Slide 4 names three upstream/inbound participants and three downstream/outbound participants. Slide 5 emphasizes “Rules, not content,” fair access among possible competitors, and clear inbound/outbound direction.

## Why CAAR is the Keystone

CAAR is the selected case organization. It governs access to the insured customer base, claims history, pricing capability, insurance license and its Legacy Information System. This resource position makes it the pivot of the proposed ecosystem. Partners reach permitted services through the proposed API Gateway; the Simulated Legacy Core has no partner-facing route.

## Niche Players and direction

| Participant | Position / direction | Contribution or service | Value for CAAR | Value for participant |
|---|---|---|---|---|
| InsurTech Startups | Upstream / Inbound | AI damage-assessment API | Faster claims assessment; the workshop’s “<2 h vs 5 days” is an illustrative target, not a measured result | Insurance use case and potential business opportunities |
| Car Makers | Upstream / Inbound | Telematics data feed | Better risk assessment and potential behavior-based pricing | Data-service monetization |
| Automotive Experts | Upstream / Inbound | Expert reports | More reliable claim evaluation | Digital collaboration with an insurance ecosystem |
| Garages | Downstream / Outbound | Repair-order API | Reduced manual work and call-center load | Simplified workflow and faster claim handling |
| Banks | Downstream / Outbound | Insurance certificate API | Digital distribution and partner integration | Additional customer-facing digital service |
| Digital Platforms (example: Ouedkniss) | Downstream / Outbound | Instant-quote API | Qualified prospect acquisition | Additional service and possible commission opportunity |

## Inbound and outbound

- **Inbound** means external partners send specialized data, reports or capabilities toward CAAR. The visual arrows point toward the Keystone.
- **Outbound** means CAAR exposes selected services or permitted information to external partners. The arrows point from the Keystone toward downstream partners.

The ecosystem API includes six partner relationships. The professor’s Task 2 flow matrix has its own four specified examples and is treated as a separate implementation concern, not silently substituted by these six relationships.

## Rules, not content

Partners remain responsible for their specialized services, such as damage analysis or expert assessment. CAAR defines which resources may be accessed and for what purpose. The proposed Gateway is the enforcement boundary for partner identity, permissions, quotas and isolation; no partner receives direct Legacy Core access.

## Fair access

Fair access means a consistent, documented access process and standardized interfaces. It does not mean every partner receives the same permissions: scopes and data access depend on role and purpose. The Phase 4 academic Gateway simulation applies authentication and authorization checks and per-partner quotas. These controls are not claims about a production CAAR deployment.

## Prototype assumptions

- CAAR is selected; SAA is not used as the case organization.
- Ouedkniss is an example digital platform, not an asserted CAAR partner.
- All participants, data exchanges and benefits are proposed academic examples.
- The Legacy Information System is simulated. No real pricing rule, customer record, contract or production interface is represented.
- The workshop’s assessment-time comparison is presented only as an illustrative target.

## Slides 3–5 verification

| Professor requirement | Implementation | File/module | Test |
|---|---|---|---|
| Insurer as Keystone; Niche Players as specialized contributors | CAAR `Keystone`; six partner records with Niche Player role | `app/schemas/ecosystem.py`, `app/services/ecosystem.py` | `test_caar_is_the_keystone`, `test_all_six_niche_players_have_correct_classification` |
| Three upstream/inbound participants | InsurTech Startups, Car Makers, Automotive Experts and their services | `app/services/ecosystem.py`, `/ecosystem` | `test_all_six_niche_players_have_correct_classification`, `test_services_match_workshop_ecosystem` |
| Three downstream/outbound participants | Garages, Banks, Digital Platforms (Ouedkniss example) | `app/services/ecosystem.py`, `/ecosystem` | `test_all_six_niche_players_have_correct_classification`, `test_services_match_workshop_ecosystem` |
| Four slide 4 assets plus Legacy Information System specified for this prototype | Five resources shown under CAAR and exposed by the resources API | `app/services/ecosystem.py`, `/api/ecosystem/resources` | `test_caar_resource_retrieval` |
| “Rules, not content” | Gateway rule-setting explanation and no-direct-Core boundary | Ecosystem page and principle response | `test_slide_five_governance_principles_are_exposed`, `test_ecosystem_website_renders_python_data` |
| Fair access for possible competitors | Consistent process with role/scope permissions, partner quotas and isolation | Principle model and page | `test_slide_five_governance_principles_are_exposed` |
| Inbound/outbound distinction | Direction enums, service modes and direction-sensitive diagram arrows | `app/schemas/ecosystem.py`, `ecosystem.html` | `test_upstream_and_downstream_relationships_match_direction`, `test_flows_api_and_response_structure` |
| Backend owns ecosystem data | Pydantic models and Python service are API and page source | `app/services/ecosystem.py`, `app/api/ecosystem.py`, `app/web/routes.py` | `test_ecosystem_overview_retrieval`, `test_ecosystem_website_renders_python_data` |

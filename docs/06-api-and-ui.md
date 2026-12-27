# 06 — API contracts and minimal web UI

## 6.1 API conventions
Base /api/v1. OpenAPI generated from typed request/response models, checked for breaking changes. All endpoints except liveness and auth entrypoints require authenticated, active identity and explicit permission/scope. Public readiness (if exposed) returns minimal status only; detailed status restricted to operational roles. IDs UUID; date ISO8601; timestamp UTC offset Z; money JSON decimal string; cursor pagination on deterministic sort (cap page size 100), never unbounded exports. Date filters use Dubai business day. Role/tenant/team assignments never inferred from client headers.
 
Write operations require Idempotency-Key for create, approve, apply, replay, run, confirm and command-style transitions; same actor/scope + operation + key + hash returns original outcome; same key different payload 409. Reauthorize before re-serving cached response. Retention configured (demo 24h; unique business constraints persist beyond). Use If-Match version on updates and decisions; stale 412, absent on required mutation 428. Mutations return new version ETag. Async jobs return 202 + run_id and status URL. Audit operation id/correlation id. Status codes 400 malformed, 401 unauth, 403 role, 404 invisible/missing object, 409 invariant/idempotency conflict, 412 stale version, 422 validation, 429 limit, 503 dependency down. Error response RFC 9457-style problem details with safe fields only, never stack traces. Use parameterized DB calls.

```json
{
  "type": "urn:idcms:problem:case-version-conflict",
  "title": "Case version changed",
  "status": 412,
  "detail": "Refresh the case and retry.",
  "code": "STALE_VERSION",
  "trace_id": "trace-example-001"
}
```

## P1.2 implemented contract

Health endpoints retain their P0 minimal status. Persistent readiness additionally checks the expected Alembic revision. Implemented auth endpoints are POST /api/v1/auth/login, /auth/refresh, /auth/logout, and GET /api/v1/me. Login accepts username/password only, and returns an opaque access token and expiry; refresh uses the HttpOnly cookie and rotates both tokens. Logout revokes the session and clears the cookie (204). GET /me is bearer authenticated, returns persisted active identity/roles/team IDs, and rejects invalid, expired or revoked access. Auth POST requests require the exact local browser Origin and X-IDCMS-CSRF: 1 header. Auth errors are sanitized problem details with correlation ID; no password echo; no-store responses. Auth commands are not domain idempotency-cache operations; refresh CAS and terminal logout implement their own retry behavior. The P1.2 UI provides login, refresh, sign-out and system status; business routes remain unimplemented. Generated OpenAPI: contracts/openapi.json.

## P1.3a case read contract

GET /cases supports status OPEN/CURED, limit 1–100 and a scoped case UUID cursor, ordered by DPD descending and database UUID ascending until scoring is implemented in P3. Cursor anchors must remain visible and match the filter; refresh the queue after data/scope changes. GET /cases/{id} returns masked account/customer references, current team, case state, report date, DPD, decimal-string amounts, language and assignment presence. Current roles and memberships are loaded per request. Collectors only see OPEN cases assigned to them in their active teams; supervisors see current authorized teams including closed cases; auditors see masked global cases; other roles alone receive 403. Missing/invisible detail or cursor yields 404. Access events write safe identifiers and trace ID to audit. No public mutation, timeline, contact or scores implemented yet. P1.3b adds the history read below.

## P1.3b history read contract

GET /cases/{id}/history?as_of=<offset-aware ISO timestamp> returns account and customer effective snapshots and newest known loan snapshot for the account at that instant. Future or timezone-naive timestamps yield 422. Unknown effective history returns null fields (baseline does not invent earlier validity). The same current C/S/A permission and case object scope as detail applies: 403 disallowed role, 404 invisible object; historical authorization cannot expand scope. The response carries no raw customer name, and money remains decimal strings. The account history panel accepts UTC time. Writes remain trusted internal services until the P2 verified publisher and later admin workflows exist.

## 6.2 Endpoint catalog (health, auth, case list/detail/history implemented)
Permissions listed are minimum; enforce object/team/assignment scope on GET, POST, PATCH, sequence/history and job results. D = data operator, C = collector, S = team supervisor, M = rule maker, K = rule checker, O = approval officer, A = auditor, P = platform admin. Service identities only explicit machine-to-machine permissions. Auditors read masked history and scoped reporting, never mutate. Sessions/role changes independently authenticated.

| Method/path | Actors | Behavior |
|---|---|---|
| GET /health/live | Public | No DB query, minimal status |
| GET /health/ready | Local/infrastructure | Connectivity status minimal; no polling cloud while idle |
| POST /auth/login, /auth/refresh, /auth/logout | Auth flow | Seed local demo or OIDC, token rotation/revocation |
| GET /me | Authenticated | roles, display identity and effective scope |
| GET /cases | C,S,A | Cursor queue by score/DPD/id, safe filters |
| GET /cases/{id} | C,S,A | Case, account/customer masked, score factors and current assignment |
| GET /cases/{id}/history | C,S,A | Account/customer/snapshot as-of with current scope |
| GET /cases/{id}/timeline | C,S,A | Contact/PTP/assignment history, sanitized |
| POST /cases/{id}/contacts | C,S | Immutable note/contact event |
| GET /collectors | S,P | Own team eligible collectors; admin identity-only view |
| POST /allocation/preview | S | Scoped case IDs/date or authorized team, no writes |
| POST /allocation/apply | S | Preview hash/snapshot reference; revalidate live, 202 |
| POST /cases/{id}/assignment-override | S | Candidate and reason, hard eligibility |
| GET /rule-sets/{code}/versions | M,K,A | Version list and approved read |
| POST /rule-sets/{code}/versions | M | Draft valid payload |
| PATCH /rule-versions/{id} | M | Edit own draft only, If-Match |
| POST /rule-versions/{id}/simulate | M,K | Sample as-of snapshot + impact, no write |
| POST /rule-versions/{id}/submit | M | Freeze payload + hash |
| POST /rule-versions/{id}/decisions | K | approve/reject, effective_from validated |
| GET /cases/{id}/promises | C,S,A | History and progress |
| POST /cases/{id}/promises | C,S | Create PENDING |
| POST /promises/{id}/confirm | C,S | Confirm and lock account |
| POST /promises/{id}/cancel | C,S | Reason + due boundary |
| POST /promises/{id}/supersede | C,S | New active promise atomically ends previous |
| GET /promises/{id}/matches | C,S,A | Payment references/signed allocations, masked |
| POST /cases/{id}/settlement-requests | C,S | DRAFT request |
| POST /approval-requests/{id}/submit | Requester | Freeze snapshot and amount |
| GET /approval-requests | S,O,A,requester | Scope and own request filters |
| GET /approval-requests/{id} | S,O,A,requester | Review details |
| POST /approval-requests/{id}/decisions | S,O | Tier/DoA independent decision |
| POST /approval-requests/{id}/withdraw | Requester | Before decision |
| GET /tasks | C,S,A,D | Scoped cases or ingestion operational tasks |
| POST /tasks/{id}/transition | C,S,D as scoped | State transition + reason |
| GET /feeds | D,A | Source metadata + freshness |
| POST /feeds/{code}/runs | D | Explicit date/window; no arbitrary URL or SQL |
| GET /job-runs | D,A,S scoped | Filters, progress |
| GET /job-runs/{id} | D,A,S scoped | Counts, timing, recon |
| GET /job-runs/{id}/rejects | D,A | Masked rejected rows, cursor |
| POST /job-runs/{id}/replay | D | Source correction manifest reference + reason, replay entire window |
| GET /audit-events | A | Filters entity/run/date; masked, append-only read |
| GET /reports/collections | S,A | KPI numerator, denominator, completeness and as_of scope |
| GET /reports/roll-matrix | S,A | Baseline buckets and counts |
| GET /reports/ptp | S,A | Outcomes, pending due, completeness |
| GET/PATCH /admin/users/{id} | P | Identity/scope admin; audited role + grant changes via explicit endpoints |

### Example write payloads
```json
{"amount":"1000.00","due_date":"2027-01-05","reason":"Synthetic commitment"}
```
POST case promises returns 201 with id, state PENDING, amount, due_date, version. Confirm uses Idempotency-Key and If-Match. UI displays active match progress and final status separately.

```json
{"action":"APPROVE","reason":"Reviewed synthetic request","payload_hash":"<server-provided-hash>"}
```
POST approval or rule decision; server validates actor, hash, version, grant and current state. For rule approval effective_from is frozen in submitted version, not chosen by approver via arbitrary body.

```json
{"business_date":"2027-01-04","team_id":"<uuid>","preview_id":"<uuid>","preview_hash":"<hash>"}
```
Allocation apply runs only within authorized team; preview is a persisted masked plan record or signed proposal token with expiration and input hash (choose via ADR), not proof live capacity remains. Recompute under lock.

## 6.3 API authorization sequence
```mermaid
sequenceDiagram
    participant U as UI / Client
    participant R as REST
    participant A as AuthZ
    participant S as Service
    participant D as DB
    U->>R: Request + bearer + version/idempotency
    R->>A: Validate issuer/signature/session, roles
    A->>D: Load current actor and scope
    alt Unauthorized or invisible
        R-->>U: 401 / 403 / 404
    else Authorized
        R->>S: Validated DTO + actor context
        S->>D: Scoped load + lock + invariant check
        S->>D: Mutation, history, audit, outbox commit
        S-->>R: Safe response
        R-->>U: JSON + ETag / problem
    end
```

## 6.4 Operational UI (small, usable and original)
React TypeScript with simple accessible component library or CSS, light/dark not required. No copied proprietary software. Sidebar routes based on permission for navigation only, server verifies permissions. Responsive laptop-first, semantic controls, keyboard focus, readable errors, skeletons and empty states. Do not overbuild design.

| Screen | Main information/actions |
|---|---|
| Login | synthetic role sign-in, clear demo marker |
| Overview | DPD distribution, cure/roll/PTP numerator-denominator, freshness/pending |
| Case queue | filters, priority/DPD/bucket, language, assignment, pagination |
| Case detail | masked customer, snapshots, factor explanation, timeline, PTP and settlement action |
| Allocation | preview changes and reasons, capacity table, apply, override |
| Rules | version list, guided form for thresholds/weights, impact preview, submit, approve/reject |
| Data operations | run history, progress, recon totals, reject queue, replay flow |
| Approval inbox | type, tier required, review, approve/reject, stale-state warning |
| Audit | filter by entity/date, masked before/after, integrity status |
| Reports | fixed KPI definitions, cohort details/completeness, no PII |
| Admin | authorized user/team/skill/language management and scoped grants |

Use actual server state, not client fake metrics. Data ops can simulate controlled failure using fixture ingestion; no unrestricted upload for public demo. Add lightweight accessibility checks and one Playwright smoke flow only after core contract tests pass.

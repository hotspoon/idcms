# 07 — Security, reliability and operations

Portfolio security design, not a certified banking system. Apply least privilege and test, document gaps honestly.

## 7.1 Trust boundaries
```mermaid
flowchart LR
    U["Untrusted browser / API caller"] -->|TLS, validated token| A["FastAPI auth + scoped use cases"]
    F["Untrusted feed files / source rows"] --> V["Validate + quarantine staging"]
    S["Read-only Oracle"] --> V
    V --> J["Ingest worker"]
    A -->|Limited app identity| DB[("SQL Server")]
    J -->|Limited ingest identity| DB
    A -->|append-only| AU["Audit table / ledger"]
    J -->|append-only| AU
    AU --> DG["External digest / integrity checkpoint"]
    VLT["Vault / secret provider"] --> A
    VLT --> J
    DB -->|read-only views| BI["Reporting principal"]
```

## 7.2 Threat model
| Risk | Control | Test |
|---|---|---|
| SQL injection | SQLAlchemy bound parameters, parameterized stored procedures, sort/filter allowlists; no dynamic rule code | malicious string treated as data, prohibited fields |
| BOLA/IDOR | scope in query + service, explicit object checks, no trusting headers | other-team/list/detail/export/job attempts |
| Privilege escalation | role and team grants server-owned, no default admin business access | multi-role self-approval denied |
| Stolen credentials | TLS verification, short-lived tokens, refresh rotation/revocation, no passwords in logs | invalid/expired/wrong audience/disabled user |
| File poisoning | size/schema/filename/hash controls, no user URLs, safe CSV export escaping | malformed/oversized/path traversal or formula |
| Duplicate money events/races | unique keys, transaction locks, signed matching and reversals | parallel confirmation/matching, reverse overrun |
| Rule abuse | typed config, bound values, immutable submitted version, independent checker | unknown field/code, stale hash, overlap |
| Audit manipulation | insert-only application role, restricted migration principal, ledger + external digest when supported | UPDATE/DELETE denies and verify integrity |
| Secret leakage | Vault/provider identity, no .env in git, sanitized logs | repository secret scan, log scan |
| Cloud cost/exposure | quotas/auto-pause, IP allowlist, no public DB passwords, no always-on polling | configuration review, budget check |

## 7.3 Identity/auth and DB principals
Local demo uses seeded unique users and Argon2id hashes (or vetted auth provider); do not ship universal secrets. Token expiry example 15 min, refresh rotation via server-side hashed token records and revocation; local session can use httpOnly SameSite cookies with CSRF protection or bearer access in memory and protected refresh. P1.2 selects opaque bearer access in memory and a host-only HttpOnly SameSite=Strict rotating refresh cookie, 15-minute access and fixed 8-hour refresh. Exact local Origin plus X-IDCMS-CSRF header required for auth POST requests, no cross-origin CORS. Raw tokens never stored in DB; Secure=false is local loopback HTTP only. See ADR 013 for tests and remaining hardening. In hosted mode prefer standards-compliant OIDC with issuer/audience/signature verification; enforce active DB user and fresh scope. TLS for all remote connections, do not set TrustServerCertificate=yes outside isolated CI fixture (explicit CI exception only), no insecure production fallback. Local password/token handling is demo-only until audited.
 
| Principal | Privileges |
|---|---|
| Migration | Schema DDL only during authorized migration window; not runtime |
| API runtime | Scoped app schema DML, approved procedure EXECUTE, audit INSERT-only; no DDL |
| Ingestion | Stage/feed/run/watermark and authorized publish operations, audit INSERT-only; no auth DDL/approval override |
| Job/dispatch | Specific business job actions and outbox state, audit append; no arbitrary user actions |
| Oracle reader | CONNECT/SELECT on two demo views only; no DML/base tables |
| Auditor/reporting | SELECT authorized masked views; no audit writes |
| Digest verifier | Read ledger and verify against separately controlled digest |
 
Use per-operation identity/separate connections where feasible; for single local process separate DB roles/config, not root/shared SA. Service tokens non-interactive and limited scope, secrets rotation documented. No granting blanket db_owner to runtime. Azure DB connection firewall restrict developer IP/approved CI opt-in. GitHub Actions ephemeral database uses unique test password from secret mechanism, never embed real credentials or log them.

## 7.4 Encryption
- TDE (database at rest, including supported encrypted backups): inspect actual Azure SQL/SQL Server feature/config, record sanitized evidence e.g. relevant DMV status with appropriate verifier privilege. For SQL Server Developer CI create/cert/key enable TDE in isolated disposable instance if supported, document backup/restore key procedures. If environment not capable mark unsupported/not tested, never fake pass. TDE is NOT column encryption or access control.
- Column-level: protect a fictional synthetic_identifier with application-layer AES-256-GCM envelope encryption using mature crypto library. Each record uses random nonce, associated data (record_id + field name + schema version), ciphertext/auth tag and key_version. Key from Vault managed secret for demo or transit provider; never store master key with data or reuse nonce under key. Decrypt only privileged service use; default masked read. Implement tamper detection and key rotation/read-old-write-new test. No searchable plaintext index. Evaluate SQL Server Always Encrypted separately only if driver and infrastructure verified; not pretend application crypto is native SQL Server feature.
- Secrets: config validates provider, credentials loaded at runtime. Offline demo environment placeholder or generated local secrets for test only, .env ignored; actual Vault integration milestone tested with dev instance on demand (dev-mode unsealed/in-memory not production security). Production concept would require trusted server, auth method, storage, rotation, backups; not provisioned here.

## 7.5 Append-only, tamper-evident audit
Audit event contains subject, actor/ref/type, action, UTC occurred_at, affected ID/type, outcome, safe before/after delta, rule/run/version, correlation ID, reason. Log denied attempts in separate secured path where business transaction would roll back; no raw secrets, tokens, wallet, actual PII or full sensitive payload. Log privileged read/access and export events to protect analytics; avoid logging every health check.
 
Canonical DB: prefer SQL Server/Azure supported append-only ledger table for audit, separate INSERT/SELECT grants, explicitly deny UPDATE/DELETE/ALTER to runtime. Capture external database ledger digest or equivalent cryptographic checkpoint outside runtime write control, with documented verify command and tamper/permissions test. Verify feature requirements on chosen edition/version; if ledger unavailable, use append-only permissions plus serialized hash chain with canonical JSON + previous hash and externally anchored digest; lock chain head and append in same transaction, no TOCTOU. SQLite demo may only enforce app invariants; mark limitation. A DBA/owner can still alter/drop/restore infrastructure or control keys; do not claim absolute immutable or legally compliant records. External digest protects detection only if independent anchor remains trustworthy.
 
No deletes of business/payment/audit history in normal runtime. Synthetic staging retention proposed 30 days, reject metadata 90 days; purge via authorized maintenance, never auto-delete audit or evidence. For demo reset explicitly ask and drop isolated database/reseed, not production data. 

## 7.6 Transaction and operational reliability
- Synchronous SQLAlchemy unit-of-work, short transaction duration, no network I/O while holding locks. Use DB constraint + consistent lock order/account then sorted collector/payment IDs; repository uses tested canonical SQL Server locking/isolation strategy. Deadlocks bounded retry with idempotency. Do not assume default isolation avoids races; test actual transaction behavior.
- Audit and outbox committed with business state. Idempotent delivery after commit; crash after send before marking delivered may repeat; sinks dedup by event ID.
- Jobs: atomic durable run lease/state, heartbeat, expiry; duplicate scheduler triggers are no-op or resume. Output state visible only when publish transaction commits. Outage budget: bounded network connect/read timeouts and retry; error responses sanitized.
- Liveness no dependencies. Readiness checks essential DB on user-triggered or explicit deployment check, not frequent Azure polling. Cloud offline/quota reached => explicit degraded error, no silent DB switch.
- Logs structured JSON (timestamp, level, trace_id, run_id, module, event, safe fields), metrics limited cardinality, no PII. Local dashboard via DB job summaries; Prometheus/Grafana optional on demand.
- Alerts mocked in offline demo and local dashboard. No real SMS/email. Monitoring heartbeat stale + outbox backlog and data completeness visible.
- Backup/recovery: provider-specific capabilities; document retention, I/O/restore constraints and actual tested recovery. For SQLite demo reproducible seed and consistent snapshot copy after stop; for SQL Server Developer test backup + restore with TDE keys if applicable; Azure SQL use provider restore capability only after verifying free eligibility/cost, do not create extra instance without approval. Practise recovery into isolated test DB not current one. Record RPO/RTO measured, not SLA promised.

## 7.7 Incident/cost runbook
1. Inspect run status/heartbeat, verify sources and reconciliation. Stop dependent jobs when stale.
2. Confirm provider quota/availability, connectivity (TLS, firewall, creds) without logging secrets.
3. Classify transient vs data error; retry safe existing run or operator-reviewed replay. Preserve previous known-good data and watermark.
4. Verify counts, audit, downstream job dependencies and due PTP completeness; communicate stale status.
5. If cost/free-tier limit approached, pause local schedules, close clients, do not enable paid overage. Offline profile is a separate synthetic environment, not live failover.

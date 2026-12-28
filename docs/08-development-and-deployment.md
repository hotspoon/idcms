# 08 — Development and deployment strategy for MacBook Air M1 8 GB

## 8.1 Profiles (explicit, not fallback)
| Profile | App | Canonical DB | Source | Intended use |
|---|---|---|---|---|
| offline | Python/Node native; optional 1 ARM VM Redis | SQLite demo adapter | fixtures | Default, cheap daily coding, demo; logic only |
| hybrid | Python/Node native; optional Compose | Azure SQL DB free offer if eligible | Oracle Autonomous demo views + files | Actual T-SQL cloud practice; manual trigger |
| mssql-ci | Linux x86-64 runner | SQL Server Developer container | synthetic fixtures | real migrations/T-SQL, procedures, lock/permission tests |
| oracle-integration | local native client / controlled CI | canonical DB or isolated test target | real isolated Oracle demo views | prove read-only Oracle adapter |
| full demo | local native or ARM64 compose | selected explicitly | same explicit adapter | video recording / limited remote sharing |
 
Do NOT require always-on cloud, static public IP, public hosting, or two database containers on the M1. Full cloud hosting is a later optional phase, not a portfolio gate. Offline adapter supports basic CRUD/functional flows; real integration results independently required. Use SQLite only in isolated generated local data. No automatic data synchronization/migration between profiles.
 
## 8.2 Resource budget
M1/8GB shared memory. Plan (estimate, not measured): native Python API 1 worker, Vite dev server, one CLI runner, browser/editor; start 1k sample, 10k after clean measurements. Use no containers for P0 offline. Later VM budget 2 CPU / 2 GiB RAM / 20–30 GB disk, start only when needed. Redis or Vault dev or worker on demand, not full observability or large DBs.
- Celery concurrency 1, prefetch 1, low pool sizes (e.g. 2 + limited overflow), bounded chunk 250–500, release sessions.
- Prefer streaming csv module / SQL batches. Pandas optional for analysis, never required for ingestion.
- No AMD64 SQL Server on M1 via emulator as default. Official support is x86-64 Linux; prove real SQL Server on that architecture. Oracle actual cloud adapter is optional during daily coding; avoid giant local Oracle container.
- Avoid keeping cloud DB awake with health-polling, connection pools or open SQL GUI. Manual jobs, short-lived connection sessions; set cloud profile pool recycling and close on idle. Backoffs bounded for sleeping DB; show loading/error honestly.
- Resource observations: Activity Monitor -> Memory Pressure, swap, CPU; VM stats; test small dataset first. If pressure yellow/red or swap grows substantially, stop optional services before increasing memory. These settings are starting suggestions, not measured optimum.

## 8.3 Local tooling setup (examples to validate once)
```bash
uname -m
python3 --version
node --version
git --version
command -v colima
command -v podman
```
Use existing container runtime if configured. If Colima desired and installed, example:
```bash
colima status
# Only if no other VM is already running; create/start configured profile.
colima start --cpu 2 --memory 2 --disk 30 --arch aarch64 --vm-type vz --runtime docker
docker stats --no-stream
colima stop
```
Podman alternative when installed: inspect existing machine before creating. For a new dedicated VM, `podman machine init --cpus 2 --memory 2048 --disk-size 30`; `podman machine start`; `podman stats --no-stream`; stop when done. Do not reinitialize existing VM or run both. Compose command compatibility should be smoke-tested with chosen runtime.
 
P0 selects uv for Python (`backend/uv.lock`) and npm for frontend (`frontend/package-lock.json`). Native Python 3.13.2 and Node 22.23.3 have been verified; supported Node baseline is 22.13+ in the 22 LTS line or 24 LTS. Both lockfiles exist, installed versions match them, and local tests/lint/typecheck/build passed. See README and P0 evidence for exact setup and limitations. Planned commands as phases become available:
```bash
make setup                 # install locked dev dependencies, no cloud
make migrate PROFILE=offline
make seed PROFILE=offline SEED=42 SIZE=1000
make dev PROFILE=offline
make test                  # no credentials or outbound network
make run-daily PROFILE=offline BUSINESS_DATE=2027-01-04
make integration-mssql     # only supported x86-64 or explicit remote test DB
```
P0 implements setup, dev, dev-api, dev-web, test, lint, typecheck, build and openapi. P1.1 adds migrate (explicit offline upgrade) and migration-sql (SQL Server DDL preview). P1.2 adds seed-identity USERNAME=collector-a (interactive per synthetic user, no overwrite). Full dataset seed and daily targets remain planned. P1.4 adds explicit integration-mssql for the isolated CI container; the GitHub Actions workflow is manually dispatched. Makefile should fail safely when required target/profile/env missing. Implement .env.example with no credential values. Store local DB/fixtures in ignored data/ directory. Database reset must require explicit confirmation.
 
## 8.4 Configuration contract
| Key | Purpose |
|---|---|
| APP_ENV | local/test/demo; never production by default |
| DB_PROFILE | offline or mssql (explicit) |
| DATABASE_URL | injected secret / local ignored file |
| SOURCE_PROFILE | fixtures or oracle (explicit) |
| ORACLE_DSN, ORACLE_USER, ORACLE_PASSWORD or wallet path | real demo source; secret provider, never git |
| BUSINESS_TZ | Asia/Dubai (fixed v1) |
| SECRET_PROVIDER | local_test/vault/provider; local_test prohibited for shared demo |
| VAULT_ADDR / auth config | no hardcoded token |
| ENABLE_BACKGROUND_JOBS | false default; manual job runner |
| REDIS_URL | optional only when Celery enabled |
| CORS_ORIGINS | exact localhost and approved demo origins |
| DEMO_DATA_ONLY | true required v1 |
| ALLOW_CLOUD_INTEGRATION | false default; explicit opt-in |
 
P1.1 retains offline-only settings: APP_ENV local/test, default SQLite in-memory URL or explicit sqlite+pysqlite:///data/idcms.sqlite, fixtures, Asia/Dubai, local_test, synthetic data required, background jobs and cloud integration disabled. The persistent URL resolves to the project-root ignored data/idcms.sqlite; only an explicit migration may create the file. Remote DB/source, demo/shared mode and Vault remain unimplemented. No CORS middleware is enabled: Vite forwards same-origin /api/v1 requests to the loopback API. Validate settings per profile as subsequent profiles are implemented; reject conflicting DB URLs and real integration without opt-in. Provider-specific secrets loaded via protected config or service identity; avoid DSN passwords in log or shell history. ODBC Driver version/ARM64 client installation and python-oracledb Thin wallet requirements verified from official documentation before hybrid setup. Never bypass TLS to fix connectivity. Keep separate source/target DB roles.
 
### P1.4 integration implementation

Manual GitHub Actions workflow (Ubuntu 24.04 x86-64, 20-minute timeout) installs the locked backend environment, ODBC Driver 18 from Microsoft and the integration-only hash-pinned Python 3.13 Linux wheel. CI driver installation uses uv with no dependency resolution or changes to the offline lock. SQL Server 2022 Developer is disposable; random masked password, loopback port, fixed hostname and fresh test DB requirement. The self-signed certificate trust exception is restricted to this test container. App engine injection is only available in explicit test mode; normal development settings still reject remote databases. The fixture uses SA solely inside the disposable environment; least-privilege runtime and audit DB grants remain P5. The image tag is mutable; the workflow logs its actual image ID and SQL Server version. P1 real execution was confirmed successful by the user on 2026-12-27; final run URL, checked-out SHA and runtime metadata remain unrecorded. See [P1.4 evidence](evidence/p1-mssql-integration.md).

References: [Microsoft SQL Server Docker quickstart](https://learn.microsoft.com/sql/linux/install-upgrade/quickstart-install-docker), [ODBC Driver Linux installation](https://learn.microsoft.com/en-us/sql/connect/odbc/linux/installing-the-microsoft-odbc-driver-for-sql-server-on-linux), [pyodbc 5.3.0 wheel details](https://pypi.org/project/pyodbc/5.3.0/).

## 8.5 Free cloud safeguards
- Azure SQL Database free offer (if eligible): select free resource with auto-pause until next allowance when quota reached, not paid continuation. Confirm actual region/account limits, billing terms and supported features in current portal before creation. Auto-pause may make DB inaccessible; no guarantees of continuous availability. Stop all local scheduled polling and clients when idle. No provider changes automatically.
- Oracle Always Free Autonomous database where eligible: isolated synthetic schema and read-only account; confirm free limits, region availability and connection requirements. Do not upgrade paid tier. No real customer data.
- GitHub Actions: private/public repository minutes and resource limitations vary; set workflow timeout, cancellation concurrency, small datasets, manual optional load tests. Use x86-64 Linux runtime with verified memory/service availability. No cloud credentials in pull requests from forks; offline checks default. Real Oracle cloud tests opt-in protected environment, or controlled compatible CI container if available and allowed.
- Public demo not required. Prefer video + reproducible offline setup and screenshots with synthetic data. If user explicitly requests a live demo, first determine host terms/cost, use read-only sanitized data, no exposed DB/localhost tunnel without auth and rate limits. Optional static portfolio can host screenshots/documentation, not a promise of persistent free backend/worker.
 
Official docs links and platform assumptions are in docs/11-decisions-and-assumptions.md. No account signup, cloud allocation or paid service has been performed. P0 local dependency installation was completed by the user and verified against the lockfiles.

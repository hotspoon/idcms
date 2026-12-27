# P0 local evidence — 2026-12-27

**Initial gate attempt: BLOCKED; resolved in the local follow-up below.** The following initial checks are preserved as history, not locked-install verification, CI evidence or production readiness.

## Environment

- Apple Silicon ARM64, macOS 26.7.2 (25G332), native CPython 3.13.2, uv 0.11.19.
- Native Node v23.7.0, npm 10.8.3. Selected target: Node 22.13+ in the 22 LTS line or Node 24 LTS; not tested. User's stated RAM: 8 GB; direct RAM query denied.
- Git 2.48.1 installed; directory is not a Git repository (git status exit 128).
- Colima executable present; no container was started. No cloud or database services provisioned.

## Actual checks

| Check | Result |
|---|---|
| Public registry DNS probes, curl -I https://pypi.org/simple/fastapi/ and https://registry.npmjs.org/react | BLOCKED, both exit 6 (could not resolve host) |
| uv lock --offline --python /opt/homebrew/bin/python3 (temporary copy of public PyPI cache) | BLOCKED, exit 1; incomplete cached wheel/metadata coverage, no uv.lock |
| uv pip install --offline (runtime and HTTP client) | BLOCKED, exit 1; resolver cannot use all required cached artifacts |
| uv sync --locked --offline --quiet | BLOCKED, exit 2: uv.lock missing |
| npm install --package-lock-only --offline --ignore-scripts --no-audit --no-fund (temporary selected public metadata cache) | BLOCKED, exit 1 ENOTCACHED, eslint; no package-lock.json |
| Python ASGI smoke using temporary unpacked cache import path (not uv install, not pytest) | PASS, exit 0: healthy live and ready 200, real in-memory SQLite SELECT 1, readiness false/SQLAlchemy failure 503, safe error (no exception content), unknown routes 404, wrong method 405, 9 unsafe config values rejected, .env.example loads, generated OpenAPI matches app |
| python3 -m compileall -q app tests | PASS, exit 0 |
| npm test (Node built-in test runner, no external dependencies) | PASS, 2 tests, exit 0; API client correct URL and error handling |
| TypeScript smoke: tsc --noEmit using extracted public cached tarballs in a temporary copy of frontend | PASS, exit 0; not a locked install. Used typescript 5.9.3, @types/react 19.2.14, @types/react-dom 19.2.3, csstype 3.2.3, vite 7.3.1, @vitejs/plugin-react 5.1.4, @types/node 22.19.11, rollup 4.62.3 |
| Uvicorn actual loopback start on temporary port 18765 | BLOCKED, startup completed then OS denied socket bind (Errno 1); process shut down, no TCP HTTP smoke |
| make -n setup dev test lint build openapi | PASS, dry run only |
| Parse all contract JSON, package/tsconfig JSON, pyproject TOML | PASS |
| Targeted source pattern scan (private key/token/credential assignment patterns) and .env existence | PASS, no matches or actual .env; not a comprehensive secret scanner |
| pytest, Ruff format/lint, ESLint, locked frontend typecheck and Vite production build | NOT_RUN, dependencies unavailable |
| Browser UI and Vite proxy HTTP smoke | NOT_RUN, dependencies and loopback socket unavailable |
| CI workflow, MSSQL, Oracle, migrations, benchmark | NOT_RUN; CI not published; database integration belongs to later phases |

Backend observed smoke imports: FastAPI 0.138.1, Pydantic 2.13.4, SQLAlchemy 2.0.51, Uvicorn 0.49.0, HTTPX 0.28.1. Starlette warned about HTTPX deprecation in TestClient; resolve the supported client choice during lock verification. None of these observations is an approved dependency pin. No dependency packages were installed globally. Temporary caches were used for smoke attempts, not vendored into the project.

## Remaining gate

In an unrestricted normal local terminal, select the supported native Node version, run the documented one-time dependency lock commands, then make setup/openapi/test/lint/build. Run both loopback processes and verify direct and proxied health endpoints. Recheck the UI in a browser and review dependency lockfiles and secrets before declaring P0 passed. Do not begin P1 until P0 gate is resolved or the user explicitly approves independent offline work with blocked status.


## Local follow-up — 2026-12-27

**P0 acceptance: PASSED (local development).** The user reported running the documented setup/check commands in their normal terminal and supplied the browser status showing both API liveness and database readiness as Available. The agent independently verified the created locks, installed dependency versions, tests, lint and build below. The user-observed browser result is not an agent-observed TCP test.

- Native Python 3.13.2 and uv 0.11.19; verified native Node 22.23.3 and npm 10.9.9 from the existing mise installation (no toolchain installation by agent).
- Both lockfiles now exist. Backend installed 26 packages matching uv.lock; frontend installed 173 package entries matching package-lock.json (50 optional entries absent on this platform).
- Locked backend: FastAPI 0.168.5, Pydantic 2.14.4, pydantic-settings 2.16.4, SQLAlchemy 2.1.10, Uvicorn 0.58.0, pytest 9.2.0, Ruff 0.17.8.
- Locked frontend: React/React DOM 19.3.1, Vite 7.3.8, TypeScript 5.9.3, ESLint 9.39.5.

| Check | Result |
|---|---|
| uv lock --check --offline (temporary cache) | PASS, exit 0 |
| uv sync --locked --offline --dry-run | PASS, exit 0; would make no changes |
| uv pip check --python .venv/bin/python | PASS, exit 0; 26 compatible packages |
| Installed Python/npm version comparisons to lockfiles; npm ls --all --json | PASS; no version mismatch or missing nonoptional npm entry |
| .venv/bin/python -m pytest -q | PASS, 15 tests, 1 warning (Starlette HTTPX TestClient deprecation), includes exact OpenAPI contract |
| .venv/bin/ruff check . | PASS |
| .venv/bin/ruff format --check . | PASS, 6 files formatted |
| npm test (Node 22.23.3 native) | PASS, 2 tests |
| npm run lint | PASS |
| npm run typecheck | PASS |
| npm run build -- --outDir /tmp/idcms-vite-build.* | PASS; isolated temporary build output, no replacement of user's dist |
| User's local browser (Check connection) | PASS — user reported both Available |
| Agent curl to loopback ports 8000/5173 | NOT_VERIFIED — curl exit 7 in agent environment; cannot establish direct connection; does not contradict user-observed browser result |
| Targeted source/lock secret-pattern and public registry review | PASS, no matches or credential-bearing lock URLs; not comprehensive |
| Published CI, SQL Server, Oracle and benchmarks | NOT_RUN; outside local P0 gate |

The user performed the installation; the agent did not repeat dependency downloads or a clean checkout. P0 is closed on the actual local setup, verified dependency consistency and checks, and user-confirmed browser behavior. Remote CI execution and whole nonfunctional requirements remain incomplete. The TestClient deprecation warning is recorded for future dependency maintenance, not a test failure. No cloud, container, Git commit or publication was performed. P1 requires explicit approval.

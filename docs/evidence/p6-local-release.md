# P6 local release evidence

## Reproducible offline demo

From the repository root, use the offline profile and a disposable local database.

```bash
make setup
make migrate PROFILE=offline
make seed-identity PROFILE=offline USERNAME=collector-a
make seed-identity PROFILE=offline USERNAME=collector-b
make seed-identity PROFILE=offline USERNAME=supervisor-a
make seed-identity PROFILE=offline USERNAME=auditor
make seed-identity PROFILE=offline USERNAME=data-operator
make seed-cases PROFILE=offline
make seed-ingestion PROFILE=offline
make dev PROFILE=offline
```

The seed commands are explicit and interactive for passwords. They create only deterministic synthetic identities and fixtures. The browser uses `http://127.0.0.1:5173` and the API remains loopback-only.

## Verified local checks

- Backend regression: 122 passed, 5 explicit SQL Server/Oracle skips, 1 existing Starlette/httpx warning.
- Ruff check and format verification: PASS.
- Frontend tests: 10 passed.
- Frontend typecheck, lint and production build: PASS.
- Real SQL Server P2 workflow: PASS by user report, with the run's final URL and image metadata not supplied to this repository.

## Explicit limitations

The Oracle protected integration remains NOT_RUN. Real P3/P4 concurrency gates, database permission proof, Vault provider, TDE capability, measured benchmark, recovery drill and external screenshots/video remain required before portfolio release acceptance. SQLite evidence is not treated as SQL Server or Oracle equivalence.

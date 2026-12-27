# Prompt to start the project with a coding AI

Use the following in the IDCMS workspace when the user approves starting P0. The roadmap and PROJECT_STATUS.md are maintained as implementation progresses. Always use the current status to resume the next incomplete slice.

> You are my senior backend and data engineering pair programmer. Build IDCMS, an original debt collection management portfolio project, using the specifications in this repository. Read AGENTS.md first, then README.md, docs/01-requirements.md, docs/02-architecture.md, docs/08-development-and-deployment.md, docs/09-implementation-plan.md and the relevant specifications. Respect the M1 8 GB resource limits and zero-cost target. Do not create paid cloud resources, use real customer data, or make a public deployment.
>
> First inspect the repository and my local toolchain (architecture, Python, Node, available container runtime, memory). Check current dependency/driver compatibility from official documentation if needed. Work on P0 only: produce a minimal repository scaffold, dependency lock strategy, reproducible offline setup, testing skeleton, settings validation and health endpoints; update PROJECT_STATUS.md. Use native ARM64 and an offline reduced-fidelity mode. Do not implement any other business module yet. If Colima or Podman is already configured, use that one and avoid starting a second VM.
>
> Explain your plan before editing, then implement P0, run the specified checks, and report files changed, actual test results, known limitations and next step. If a decision is not specified or a cloud capability is missing, ask me or record a blocking assumption; do not invent bank requirements or substitute a mock and call it a completed integration. Stop after P0 acceptance gate.

## Continue after each milestone
> Read AGENTS.md, PROJECT_STATUS.md and the next milestone in docs/09-implementation-plan.md. Implement only the next incomplete milestone. Preserve completed behavior, migrations, tests and security. Re-run tests and update evidence/traceability. Stop when its gate is reached; do not claim untested capabilities.

## Ask the agent to review before a release
> Act as a reviewer. Compare the implementation with requirement IDs, business invariants, security requirements and acceptance gates. Identify correctness, race, data integrity, authorization and resource problems; verify tests and real database evidence. Do not modify files until I approve the review findings. Mark unsupported claims explicitly.

## First commands (examples, not a completed implementation)
```bash
cd /Users/faris/Documents/gulftalent/idcms
# Initialize Git only in the approved P0 setup if needed.
git --version
uname -m
python3 --version
node --version
command -v colima || command -v podman
```
Do not run both Podman Machine and Colima. P0 Makefile targets and dependency locks exist; the local gate passed as recorded in PROJECT_STATUS.md. Await approval before P1. Compose services remain planned.

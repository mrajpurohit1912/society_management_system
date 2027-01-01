# Society Management System (Multi-Tenant SaaS)

Full-stack multi-tenant residential community SaaS platform with an async **FastAPI** backend (**PostgreSQL 16**, **Redis 7**, **SQLAlchemy 2.0**, **Alembic**) and a **Next.js 16 / TypeScript** frontend.

## Key Capabilities
- **Multi-Strategy Authentication & RBAC:** Email, Username, Mobile OTP, and Google OAuth with JWT access tokens, hashed refresh-token sessions (`jti`-unique), and scoped roles (Platform Admin, Society Admin, Committee, Resident, Security Guard).
- **Society Operations:** Onboarding leads & subscriptions, Building → Floor → Unit → Resident/Vehicle hierarchies.
- **Resident & Gate Workflows:** Pre-approved QR/6-digit passcode visitor passes & gatekeeper logs, complaint ticketing & comments, targeted notices & read receipts, and maintenance invoicing/payments (pluggable gateway adapters).

## Quick Start

```bash
make install          # Install locked backend (uv) and frontend (npm) dependencies
make hooks-install    # Install local pre-commit hooks (ruff, basedpyright, gitleaks)
make up               # Start PostgreSQL 16, Redis 7, and Jaeger via Docker Compose
make migrate          # Apply Alembic migrations
make dev-backend      # Run FastAPI (override PORT=8000 WORKERS=4)
make dev-frontend     # Run Next.js dev server
```

Run `make` (or `make help`) to list all available targets.

## Quality, Testing & CI/CD
- **Checks locally:** `make check` runs `ruff check`, `ruff format --check`, `basedpyright`, `pytest` (`>= 80%` coverage gate), and frontend `eslint` / `tsc --noEmit` / `next build`.
- **GitHub Actions CI (`.github/workflows/ci.yml`):** Runs lint/format/typecheck, **PostgreSQL 16 + Redis 7** service containers with Alembic round-trip (`upgrade → downgrade → upgrade`), frontend build, and Gitleaks secret scanning.
- **Gated Deploy (`.github/workflows/deploy.yml`):** Triggers only after CI succeeds on `main`; builds a hardened multi-stage non-root Docker image, scans with Trivy (`CRITICAL,HIGH`), pushes immutable `:sha-<commit>` + `:latest` tags to GHCR, deploys to Render, and verifies live `/health`.

## Performance & Benchmarks
Load testing (`k6`) and distributed tracing (OpenTelemetry + Jaeger) findings, root-cause analyses, and before/after metrics are documented in:
- [docs/performance/01-baseline-and-bottlenecks.md](docs/performance/01-baseline-and-bottlenecks.md)

Highlights so far:
- Fixed same-second concurrent refresh-token collisions (`jti` claim) — `50 VUs` error rate **8.82% → 0.00%**.
- Replaced 10 cascading `lazy="selectin"` relationships with `lazy="raise"` + explicit `selectinload()` — login `SELECT`s reduced from **19 → 8** (`50 VUs` median latency **386 ms → 277 ms**).
- Diagnosed "phantom" `728 ms` DB span via `EXPLAIN ANALYZE` (`0.106 ms` actual query time), isolating synchronous `bcrypt` event-loop starvation as the primary remaining bottleneck.

```bash
make seed             # Seed synthetic dataset (10 societies, 1,000 users, 2,000 notices, 5,000 visitors)
make k6-smoke         # 5 VUs, 30s
make k6-baseline      # 50 VUs, 1m
make k6-stress        # Ramp 50 -> 150 -> 300 VUs
```

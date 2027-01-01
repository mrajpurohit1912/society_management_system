# Performance Characterization Report — Baseline & Bottleneck Analysis

**Service:** `society-backend` (FastAPI + async SQLAlchemy 2.0 + `asyncpg`)  
**Branch:** `test/kubernetes-setup`  
**Tools:** Grafana `k6`, OpenTelemetry (OTLP/HTTP), Jaeger, PostgreSQL `EXPLAIN ANALYZE`

---

## 1. Test Environment

| Component | Configuration |
| :--- | :--- |
| **Host Machine** | Linux laptop, 16 CPU cores (running app, `k6`, and Docker locally) |
| **Backend Server** | FastAPI + Uvicorn (Python 3.13, `uv`), 1 worker vs. 4 workers |
| **Database** | PostgreSQL 16 (`postgres:16-alpine` via Docker Compose) |
| **DB Connection Pool** | `pool_size=20`, `max_overflow=10` (max `30` connections **per worker**) |
| **Cache / Tracing** | Redis 7 (`redis:7-alpine`), Jaeger (`jaegertracing/all-in-one:latest`, OTLP HTTP `:4318`) |
| **Synthetic Dataset** | Seeded via [`backend/scripts/seed_perf_data.py`](../../backend/scripts/seed_perf_data.py): 10 societies, 50 buildings, 250 floors, 1,000 units, 1,000 users/credentials/roles, 2,000 notices, 5,000 visitor passes & logs |

---

## 2. Methodology

Traffic mix executed via [`backend/scripts/load_test.js`](../../backend/scripts/load_test.js) with `sleep(0.2)` pacing between iterations:

| Weight | Endpoint | Archetype |
| :--- | :--- | :--- |
| **60%** | `GET /api/v1/societies/{society_id}/notices` | Read I/O + JSON serialization |
| **30%** | `POST /api/v1/societies/{society_id}/visitor-passes` | Transactional DB write |
| **10%** | `POST /api/v1/auth/login` | CPU-bound (`bcrypt`) + DB lookups + token insert |

Commands used:
```bash
# Smoke
k6 run --vus 5 --duration 1m backend/scripts/load_test.js

# Baseline
k6 run --vus 50 --duration 1m backend/scripts/load_test.js

# Higher load
k6 run --vus 100 --duration 1m backend/scripts/load_test.js
```

> **Caveats:** Benchmarks ran on a single developer workstation alongside Docker and `k6`, and `load_test.js` uses `Math.random()` for the `60 / 30 / 10` split (introducing slight run-to-run variance in exact login ratio). Numbers represent comparative engineering baselines rather than isolated cloud production benchmarks.

---

## 3. Results Progression

### A. Smoke Test (`5 VUs`)

| Run | Duration | Requests | Pass Rate | QPS | Avg | Median (`p50`) | `p95` | Max | Data Received |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Before fixes** (1 worker, OTel ON) | 30s | 429 | 93.24% (50% login failed) | 13.97/s | 154.78 ms | 78.97 ms | 428.27 ms | 575.30 ms | 38 MB (1.2 MB/s) |
| **After `jti` + `lazy="raise"`** (4 workers, OTel ON) | 1m | 1,252 | **100.00%** | **20.61/s** | **39.84 ms** | **18.40 ms** | **197.33 ms** | 541.96 ms | 111 MB (1.8 MB/s) |

### B. Baseline Load (`50 VUs`)

| Run | Workers | OTel | Duration | Requests | Error Rate | QPS | Avg | Median (`p50`) | `p90` / `p95` | Max | Data Received |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Before fixes** | 1 | ON | 2m | 2,992 | 6.35% (63% login failed) | 24.63/s | 1.81 s | 1.73 s | 2.70 s / 2.97 s | 4.68 s | 264 MB (2.2 MB/s) |
| **Before fixes** | 4 | ON | 2m | 9,547 | 8.82% (88% login failed) | 78.81/s | 429.45 ms | 386.25 ms | 839 ms / 989 ms | 2.87 s | 874 MB (7.2 MB/s) |
| **After `jti` + `lazy="raise"`** | 4 | ON | 1m | 4,868 | **0.00%** | 78.85/s | 421.63 ms | 277.40 ms | 1.05 s / 1.29 s | 2.33 s | 438 MB (7.1 MB/s) |
| **Latest Run 1** | 4 | OFF | 1m | 5,668 | **0.00%** | 92.49/s | 331.20 ms | 266.40 ms | 726 ms / 928 ms | 2.09 s | 506 MB (8.3 MB/s) |
| **Latest Run 2** | 4 | ON | 1m | 6,130 | **0.00%** | **100.63/s** | **290.38 ms** | **229.48 ms** | **669 ms / 855 ms** | **1.49 s** | 561 MB (9.2 MB/s) |

> **Key takeaway on tracing overhead:** Run 2 (OTel **ON**) outperformed Run 1 (OTel **OFF**), showing that `BatchSpanProcessor` tracing is **not** the primary bottleneck at ~100 req/s. The variation across runs reflects warm DB/OS caches and `Math.random()` login ratio drift.

### C. Saturation Curve (`4 Workers`, Current Unoptimized Auth & Notices)

| Concurrency | QPS | Median (`p50`) | `p95` | Max | Error Rate | Data Received |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **5 VUs** | 20.6 req/s | 18.4 ms | 197.3 ms | 542 ms | 0.00% | 1.8 MB/s |
| **50 VUs** *(warm)* | 100.6 req/s | 229.5 ms | 854.6 ms | 1.49 s | 0.00% | 9.2 MB/s |
| **100 VUs** | **119.2 req/s** | **577.2 ms** | **1.36 s** | **2.71 s** | **0.08%** (6 / 7,288) | **11 MB/s** |

Doubling users from `50 → 100 VUs` yielded only **+18.5% throughput** while median latency rose **2.5×**, confirming the current 4-worker saturation wall sits around **~120 req/s** (Little's Law check: `100 / (0.628 + 0.200) = 120.8 req/s`).

---

## 4. Root Cause Analyses (RCAs)

### RCA 1 — Same-Second Refresh Token Collisions (`Fixed` — commit `145bb45`)
- **Symptom:** `50–88%` of `POST /api/v1/auth/login` requests failed under concurrency; Jaeger marked the `INSERT INTO refresh_tokens` span with `error = true`.
- **Root Cause:** `TokenService.create_refresh_token()` encoded `exp` (whole-second JWT precision) without a unique `jti`. Two logins for the same user within the same second generated identical `token_hash` values, violating the `UNIQUE` constraint on `refresh_tokens.token_hash`.
- **Fix:** Added `"jti": uuid.uuid4().hex` to refresh JWT payloads in `backend/app/authentication/security.py` (matching `create_access_token`).
- **Impact:** Error rate at `50 VUs` dropped from **8.82% → 0.00%**.

### RCA 2 — Cascading `lazy="selectin"` Over-Fetching (`Fixed` — commit `e81a33d`)
- **Symptom:** Jaeger traces showed **19 `SELECT` spans (25 total spans)** for a single `POST /api/v1/auth/login`.
- **Root Cause:** Model-level `lazy="selectin"` on `UserModel` (`credentials`, `refresh_tokens`, `activation_tokens`) and `SocietyModel` (`buildings → floors → units → residents / vehicles`, `roles`, `subscription`) silently loaded entire object graphs even when login did not read them.
- **Fix:** Migrated all 10 relationships to `lazy="raise"` with `passive_deletes=True`, added explicit `selectinload(UserModel.credentials)` in `list_pending_memberships` and `get_payment_by_id`, and guarded unloaded `unit.residents` in `InvoiceService._format_invoice`.
- **Impact:** Login trace dropped from **19 `SELECT`s / 25 spans → 8 `SELECT`s / 15 spans**; `50 VU` median latency dropped from **386 ms → 277 ms (−28%)** immediately after the fix.

### RCA 3 — "Phantom" DB Latency from Event-Loop Starvation (`Open`)
- **Symptom:** In trace `c27765b` (`POST /api/v1/auth/login`, `1.22s` total), Jaeger reported **`SELECT subscriptions WHERE society_id = $1`** taking **`728.16 ms`** starting at `415.92 ms`.
- **Investigation:** Running `EXPLAIN ANALYZE` directly against PostgreSQL proved the database itself was **~6,870× faster**:
  ```text
  Index Scan using subscriptions_society_id_key on subscriptions
    (cost=0.15..8.17 rows=1 width=248) (actual time=0.018..0.019 rows=0 loops=1)
  Planning Time: 1.240 ms
  Execution Time: 0.106 ms
  ```
- **Root Cause:** Because the connection was already checked out (`connect` was an earlier span) and every other query in the trace was also inflated (`6.6–74.6 ms`), the `728 ms` occurred while the worker's single asyncio event loop was **frozen by synchronous `bcrypt.checkpw()` calls** (~180 ms each) from concurrent logins — leaving the `0.1 ms` DB response sitting unread in the socket buffer.
- **Planned Fix:** Offload `PasswordHasher.verify_password` and `hash_password` via `await asyncio.to_thread(...)` in async auth paths (bcrypt's C extension releases the GIL).

```mermaid
flowchart LR
  A["Req A sends SELECT (t=416ms)"] --> B["Postgres replies in 0.1ms"]
  B --> C["Reply waits in OS socket buffer"]
  D["Concurrent logins run sync bcrypt (~180ms x 4)"] --> E["Event loop frozen (~720ms)"]
  E --> C
  C --> F["Jaeger stops timer at t=1144ms (728ms span)"]
```

### RCA 4 — Unpaginated `GET /notices` & Unbounded `read_receipts` (`Open`)
- **Symptom:** `650 MB` received vs. `3.5 MB` sent in 1 minute at `100 VUs` (**11 MB/s** outbound, ~186× asymmetry).
- **Root Cause:**
  1. `list_active_notices_for_resident()` returns all active notices (~200 rows, ~148 KB/response) with no pagination.
  2. `selectinload(NoticeModel.read_receipts)` loads all residents' read receipts per notice (unbounded as resident count grows).
  3. `list_active_notices_for_user()` performs 3 sequential lookups (`membership → unit → floor`) to resolve `building_id`.
- **Planned Fix:** Add pagination (`limit=20`), Gzip/Brotli compression, query only the current user's read receipt, and collapse the 3 lookups into 1 `JOIN`.

### RCA 5 — 6 Cross-Endpoint Errors at `100 VUs` (`Open — To Confirm`)
- **Symptom:** `0.08%` failure rate across all 3 endpoints (`3` visitor pass, `1` notices, `2` login) at `100 VUs`.
- **Suspect:** `4 workers × (pool_size=20 + max_overflow=10) = 120` max possible connections vs. PostgreSQL's default `max_connections = 100`.
- **Action:** Re-run `100 VUs` while capturing Uvicorn stdout (`tee /tmp/uvicorn.log`) and checking `docker logs society_postgres` to confirm whether `TooManyConnectionsError` fired; tune `pool_size + max_overflow` (or introduce PgBouncer at scale).

### RCA 6 — Settings Bug with `OTEL_ENABLED` (`Fixed locally, pending commit`)
- `os.getenv("OTEL_ENABLED")` ignored `.env` values because `pydantic-settings` populates `settings.*` rather than `os.environ`. Moved `OTEL_ENABLED` and `OTEL_EXPORTER_OTLP_ENDPOINT` into `Settings` in `backend/app/core/config.py` and updated `backend/app/main.py` (while `tests/conftest.py` and CI override via OS env var `OTEL_ENABLED=false`).

---

## 5. Planned Next Optimizations

- [ ] Offload synchronous `bcrypt` calls with `asyncio.to_thread()` across async auth routes
- [ ] Paginate `GET /api/v1/societies/{society_id}/notices` and replace unbounded `read_receipts` eager load
- [ ] Collapse `unified_login` credential + user lookup into `get_user_by_credential()` and `membership → unit → floor` into 1 `JOIN`
- [ ] Tune DB connection pool per worker (`workers × max_per_worker < postgres max_connections`)
- [ ] Switch `load_test.js` to deterministic `k6` `scenarios` with per-endpoint `p95` thresholds and randomized login users (`perf_user_1..50`)
- [ ] Confirm `100 VUs` errors via captured logs and re-benchmark after fixes (discard 1 warmup run, average 3 runs)
- [ ] Move hardcoded defaults flagged by `S105` (`ADMIN_REGISTRATION_SECRET`, `Admin@12345`) out of source code

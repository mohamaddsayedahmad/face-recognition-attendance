# Backlog

Planned improvements and deferred work items.

---

## High Priority

### Audit Log Table (Migration 004)
- Add an `audit_log` table tracking admin/teacher actions (who created an account, who finalized a session, etc.)
- Requires a new numbered SQL migration file `infrastructure/database/migrations/004_audit_log.sql`
- Add `IAuditLogRepository` interface to `core/interfaces.py`
- Implement `SQLiteAuditLogRepository` in `infrastructure/database/audit_repo.py`
- Wire into `AuthService.create_account()`, `AttendanceService.finalize_session()`, and `NotificationService`

### Student Self-Service Endpoints
- `GET /api/v1/students/me/courses` — student views enrolled courses
- Students can already read their own records through `GET /api/v1/attendance/`

---

### Recognition Benchmark
- Measure accuracy, false accepts and false rejects with `ai/metrics.py` on a labelled dataset
- Tune the 0.50 match threshold and the blink settings from the results

### Stronger Liveness Check
- Compare eye opening with each person's own normal instead of one fixed limit
- Ignore changes caused by tilting a photo, and test with real printed photos

### Multi-Encoding Registration
- Connect `ai/face_encoder.py` to registration so each student keeps several quality-checked encodings

---

## Medium Priority

### Refresh Tokens
- Current JWT tokens expire after 60 minutes with no rotation mechanism
- Add `POST /api/v1/auth/refresh` accepting a long-lived refresh token; return a new short-lived access token
- Store refresh token hash in `accounts` table with expiry

### Admin Account Management Endpoints
- `GET /api/v1/admin/accounts` — list all accounts (admin only)
- `PATCH /api/v1/admin/accounts/{id}/deactivate` — disable an account
- Currently `account_repo.set_active()` exists in infrastructure but has no API surface

### Pagination for List Endpoints
- `GET /api/v1/users/`, `GET /api/v1/attendance/` return unbounded lists
- Add `?limit=` / `?offset=` query parameters with sane defaults (e.g. `limit=100`)

### Structured Error Responses
- Standardise all HTTP error bodies to `{"error": "...", "code": "NOT_FOUND", "detail": {...}}`
- Currently some endpoints return FastAPI defaults and others return custom shapes

---

## Low Priority

### OpenTelemetry Tracing
- Instrument FastAPI routes with OTEL spans
- Export to Jaeger or OTLP endpoint via `opentelemetry-sdk`

### CI Pipeline
- Add a GitHub Actions workflow: `pytest --cov` + `bandit -r .` + `pip-audit` on every push
- Currently all checks run manually

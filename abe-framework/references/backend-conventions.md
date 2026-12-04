Read when building or changing backend APIs, jobs or integrations in any stack (Laravel, Django/DRF, Go, Rust, Node).

# Backend conventions (user rules)

1. **Response and error format:** one envelope for every endpoint. Errors are `application/problem+json` (RFC 9457): `type`, `title`, `status`, `detail`, plus a business `code` (`DOC_ALREADY_POSTED`) and per-field `errors` for validation. Status codes: 400 malformed, 401 unauthenticated, 403 forbidden, 404 not found (also for other companies' records), 409 conflict (duplicate, `version` mismatch, invalid status transition), 422 validation, 429 rate limited. Never return stack traces or SQL errors to clients.
2. **Idempotency:** create/post/approve endpoints accept an `Idempotency-Key` header; store key + request hash + response per user for 24h and return the stored response on repeat, 409 if the same key comes with a different body. Prevents double-submit duplicates.
3. **Authorization (RBAC per company):** `roles`, `permissions`, `role_permissions`, `user_company_roles` are master data. Check permission in the application layer (policy/use case) on every action, scoped to the current company; hiding UI buttons is not authorization.
4. **Validate at the boundary:** Form Request / DRF serializer / validator struct turns the request into a typed DTO before the use case; inner layers never see the raw request or ORM models from it.
5. **Lists:** every list endpoint paginates (default 20, max 100). Filters and sort fields come from a whitelist; never pass a client-supplied column name to the ORM.
6. **Logging and request ID:** structured JSON logs with `request_id` (accept `X-Request-Id` or generate one), user, company; the same `request_id` goes into `audit_logs.request_id` and job payloads. Never log secrets, tokens or personal data.
7. **Background jobs:** reports, exports, email, external API calls run in queued jobs: idempotent (safe to retry), bounded retries with backoff, dead-letter/failed-job table, `request_id` carried along. HTTP handlers only enqueue.
8. **Versioning and health:** routes under `/api/v1/...`; breaking changes get `/v2`. Expose `/health` (process up) and `/ready` (DB/queue reachable) for ECS/EC2 checks and the `ci-cd` smoke test.
9. **Rate limiting:** login, OTP/password reset and public endpoints are rate limited per IP and per account; return 429 with `Retry-After`.

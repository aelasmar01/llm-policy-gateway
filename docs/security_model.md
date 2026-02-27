# Security Model

## Trust boundaries

- Untrusted: client requests, prompt content, provider outputs.
- Semi-trusted: provider API responses and OPA service availability.
- Trusted: gateway runtime, Postgres, Redis, signing secret store.

## Secrets handling

- API keys are hashed at rest using Argon2.
- Provider credentials and signing secret are loaded only from env vars.
- `.env.example` documents required env vars; no secrets are committed.

## Data minimization

- Audit records persist redacted request/response payloads by default.
- Prompt raw content is excluded from logs.
- Policy logs include metadata and reasons, not prompt bodies.

## Audit integrity

- Canonical event JSON is hashed with SHA-256.
- `signature = HMAC_SHA256(AUDIT_SIGNING_SECRET, event_hash)`.
- `prev_hash` creates a per-tenant tamper-evident chain.
- Validation tests detect mutation and chain tampering.

## Access control

- Tenant-scoped API keys resolve tenant identity at request time.
- Revoked or invalid keys return `401`.
- Policy denials return `403` and block provider calls.

## Runtime controls

- Tenant-scoped rate limiting with Redis.
- Policy-gated cache writes/reads.
- OPA fail-open/fail-closed behavior configured via `POLICY_FAIL_CLOSED`.

## Observability and forensics

- One structured summary log line per request with request ID.
- Prometheus metrics for latency, deny reasons, cost, and cache behavior.
- OpenTelemetry traces for inbound/outbound and DB operations.
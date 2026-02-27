github repo: https://github.com/aelasmar01/llm-policy-gateway

End Product Specification (what “done” looks like)
What the gateway does

A production-grade, multi-tenant LLM gateway that sits between clients and LLM providers:

Client → FastAPI Gateway → Auth (tenant key) → Rate limit/cache → OPA policy check → Provider adapter call → Redaction → Signed audit persist (Postgres) → Response + Metrics/Traces

Must-have properties

OpenAI-compatible HTTP surface for core endpoints (at minimum chat completions), so clients can point existing SDKs at this gateway.

Tenant-scoped API keys (hashed at rest), with per-tenant policy, rate limits, and audit isolation.

OPA/Rego policy enforcement (deny/allow + reasons), enforced before provider calls.

Pluggable provider adapters (OpenAI first, others optional but scaffolded) behind a stable interface.

Redaction pipeline (request + response) with redaction summary in audit records and logs, without storing sensitive raw content by default.

Signed audit events persisted in Postgres (tamper-evident) + structured logs.

Redis for rate limiting and optional caching (policy-controlled).

Observability: OpenTelemetry traces, Prometheus metrics, Grafana dashboards; metrics include p95 latency, policy blocks, request cost.

Langfuse integration for prompt/trace analytics.

promptfoo regression suite that must pass in CI.

Security tooling in CI: ruff, mypy, pytest, Semgrep, Trivy, gitleaks; pre-commit hooks; Docker/Compose environment.

Repo artifacts: architecture + data flow diagrams, policy library, load tests, sample client, security/threat model.

Global success criteria (repo-level)

Gateway overhead latency (mock provider): p95 ≤ 80ms, p99 ≤ 150ms at 50 RPS (measured by load test hitting mock adapter; excludes real provider latency).

Policy enforcement: at least 3 deny scenarios covered by tests + promptfoo; metrics show deny counts and reasons.

Cost-per-request dashboard: Grafana panel showing cost by tenant and model (from token usage * configurable pricing table).

promptfoo suite passes in CI on main.

CI blocks merges when lint/type/test/security checks fail.

Codex Execution Rules (apply to every issue)

Create a GitHub issue with the exact title and body.

Create a dedicated branch per issue: issue/<NN>-<slug>.

Every branch must include:

implementation + tests

docs updates if relevant

CI passing locally (or in pipeline)

Merge order: small, isolated PRs; no “mega-PR”.

No secrets committed. Provide .env.example.

GitHub Issues (each issue = one branch)
Issue 01 — Repo scaffold + Python tooling baseline

Branch: issue/01-scaffold-tooling

Build

Initialize Python 3.11 project using uv.

Add ruff, mypy, pytest, pytest-asyncio, httpx, pre-commit.

Add pyproject.toml with ruff/mypy/pytest config.

Add Makefile (or justfile) with: lint, typecheck, test, fmt, run, docker-up, docker-down.

Fulfillment criteria

uv sync works from a fresh clone.

uv run ruff check . passes.

uv run mypy . passes (even if minimal typing initially).

uv run pytest -q passes (with at least one placeholder test).

pre-commit install works and hooks run.

Issue 02 — FastAPI service skeleton + health endpoints

Branch: issue/02-fastapi-skeleton

Build

Create FastAPI app with:

/healthz (liveness)

/readyz (readiness; checks DB/Redis/OPA connectivity where applicable later)

/metrics placeholder (wired in later; can return 404 until metrics issue)

Add structured JSON logging (basic) with request correlation id middleware (generate if absent).

Fulfillment criteria

uv run uvicorn app.main:app --reload starts.

GET /healthz returns 200 { "status": "ok" }.

Every request log line includes request_id.

Issue 03 — Docker + Compose dev environment (Postgres, Redis, OPA)

Branch: issue/03-docker-compose-core

Build

Add Dockerfile for gateway (multi-stage ok).

Add docker-compose.yml with services:

gateway

postgres

redis

opa (OPA server with mounted policy bundle directory)

Add .env.example and compose wiring.

Fulfillment criteria

docker compose up --build starts all services.

gateway can reach postgres, redis, opa on the compose network.

README includes “Quickstart (Docker Compose)”.

Issue 04 — Configuration system + secrets handling

Branch: issue/04-config-settings

Build

Implement config using Pydantic Settings (or equivalent) with:

DB URL, Redis URL, OPA URL

audit signing secret

provider credentials placeholders

env APP_ENV (dev/test/prod)

Centralize config in app/core/settings.py.

Fulfillment criteria

Missing required env vars produce clear startup errors.

.env.example documents every variable.

No secrets hardcoded anywhere.

Issue 05 — Postgres schema + migrations for tenants + audits

Branch: issue/05-db-schema-migrations

Build

Add migrations (Alembic or equivalent).

Tables (minimum):

tenants (id, name, status, created_at)

api_keys (id, tenant_id, key_hash, name/label, created_at, revoked_at)

audit_events (id, tenant_id, request_id, timestamp, provider, model, policy_decision, policy_reasons, redaction_summary, request_redacted, response_redacted, token_usage, cost_usd, latency_ms, signature, prev_hash, event_hash)

Store redacted request/response bodies by default (raw not stored).

Fulfillment criteria

docker compose up + migration init results in created tables.

Unit test confirms inserting a tenant + api key + audit event works in a test DB.

Issue 06 — Tenant-scoped API key auth (hashed at rest)

Branch: issue/06-tenant-auth

Build

Authentication middleware:

Accept Authorization: Bearer <api_key> (primary) and X-API-Key (secondary).

Lookup key hash in DB; resolve tenant.

Attach tenant_id to request context.

Key hashing: use a modern KDF (Argon2/bcrypt) and constant-time compare.

Add simple admin CLI command (or script) to create a tenant + key for local dev.

Fulfillment criteria

Requests without key → 401.

Invalid/revoked key → 401.

Valid key → request context contains tenant_id.

Integration test covers the above.

Issue 07 — Gateway API contract: OpenAI-compatible chat completions (non-streaming)

Branch: issue/07-openai-chat-endpoint

Build

Implement POST /v1/chat/completions compatible payload shape (minimum required fields):

model, messages, optional temperature, max_tokens

Response shape mimics OpenAI structure (id, object, choices, usage).

Add request validation + error responses with consistent format.

Fulfillment criteria

Sample client can call endpoint and receive a correctly shaped response (using mock provider initially).

OpenAPI docs render and include this endpoint.

Tests validate schema compatibility and 400s on invalid input.

Issue 08 — Provider adapter interface + mock provider

Branch: issue/08-provider-interface-mock

Build

Create provider abstraction:

ProviderAdapter interface: chat_completions(request, tenant_ctx) -> response

Standardized internal request/response types

Implement MockProviderAdapter returning deterministic output and token usage.

Fulfillment criteria

Gateway uses adapter interface (no direct provider calls in route handler).

Tests run fully offline using mock adapter.

Mock adapter supports predictable latency injection for load tests later.

Issue 09 — OpenAI provider adapter (pluggable)

Branch: issue/09-provider-openai

Build

Implement OpenAIAdapter behind the interface.

Support base URL override (so it can call OpenAI or compatible backends).

Parse provider usage data to populate token_usage and cost_usd calculation inputs.

Fulfillment criteria

Adapter can be selected via config (e.g., PROVIDER=openai).

Unit tests cover request mapping and response normalization using mocked HTTP responses.

Issue 10 — OPA policy integration: decision contract + enforcement

Branch: issue/10-opa-policy-enforcement

Build

Define a strict policy input/output contract:

Input includes tenant_id, endpoint, model, prompt metadata, redaction signals, requested params.

Output includes allow/deny, reasons, optional mutations (e.g., force model, cap max_tokens, disable caching).

Gateway calls OPA before provider. Deny returns 403 with reasons.

Log policy decision (no sensitive prompt content in logs).

Fulfillment criteria

Denied request never reaches provider adapter (verified by test).

OPA down behavior is explicit via config:

fail_closed=true → deny when OPA unavailable

fail_closed=false → allow with “policy_unavailable” reason

Integration tests cover allow + deny + OPA unavailable.

Issue 11 — Policy library (Rego) + policy tests

Branch: issue/11-policy-library-tests

Build

Add policies/ with:

baseline allow policy

deny examples: blocked models, max token cap, banned terms category (simple)

tenant-specific overrides (by tenant_id)

Add policy tests using opa test.

Fulfillment criteria

opa test policies/ -v passes in CI (run via Docker if needed).

At least 3 deny cases + 2 allow cases proven by policy tests.

Issue 12 — Redaction pipeline (request + response) with audit-safe storage

Branch: issue/12-redaction-pipeline

Build

Implement redaction stages:

Pre-policy: compute redaction signals (detectors) without mutating prompt unless configured

Pre-provider: optionally redact request before sending (policy-driven)

Post-provider: redact response before returning + persisting

Provide default detectors (regex-based): emails, phone numbers, SSNs (basic), API-key-like patterns.

Persist only redacted payloads in audit_events.

Fulfillment criteria

Tests prove redaction replaces sensitive patterns and records a summary:

count per type, list of applied rules (names only)

No raw sensitive substring is persisted to DB in default mode.

Audit record includes redaction_summary.

Issue 13 — Signed audit events (tamper-evident chain)

Branch: issue/13-signed-audit-events

Build

Create canonical JSON representation of each audit event.

Compute:

event_hash = sha256(canonical_event_json)

signature = hmac_sha256(AUDIT_SIGNING_SECRET, event_hash)

prev_hash chaining per tenant (or global), stored in row

Store event_hash, prev_hash, signature.

Fulfillment criteria

Test verifies:

signature validates for stored event

changing any field breaks validation

chain validation detects tampering for a sequence

Issue 14 — Redis rate limiting (tenant-scoped) + headers

Branch: issue/14-redis-rate-limits

Build

Token bucket or sliding window per tenant_id (simple + correct).

Return standard-ish headers:

X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset

Rate limits are policy-configurable (OPA can set limits or deny).

Fulfillment criteria

Exceeding limit returns 429.

Tests cover limit behavior and header values.

Rate limiting happens before provider call.

Issue 15 — Optional response caching (Redis) gated by policy

Branch: issue/15-redis-cache-policy-gated

Build

Cache key based on a stable hash of:

tenant_id + normalized request body + selected model + relevant params

Cache only if OPA response sets cache_allowed=true.

Cache stores redacted response only.

Fulfillment criteria

With caching allowed: second identical call returns cached response and indicates cache hit via header X-Cache: HIT.

With caching denied: no cache writes occur.

Tests cover both paths.

Issue 16 — Structured logging + request context propagation

Branch: issue/16-structured-logging

Build

JSON logs with fields:

request_id, tenant_id, route, provider, model, decision, latency_ms, cost_usd

Ensure no prompt content is logged (only metadata).

Fulfillment criteria

Log schema validated by tests (e.g., capture log output and assert keys).

Every request produces exactly one summary log line at end of request.

Issue 17 — OpenTelemetry tracing (FastAPI + outbound + DB)

Branch: issue/17-otel-tracing

Build

Add OpenTelemetry SDK and instrumentation for:

FastAPI inbound

httpx outbound (OPA + provider)

DB driver

Add trace attributes:

tenant_id, provider, model, policy decision, cache hit/miss

Provide local exporter in compose (OTLP endpoint; can be Grafana Tempo or OTEL collector).

Fulfillment criteria

Traces appear in local observability stack.

Trace spans include OPA call span and provider call span.

Issue 18 — Prometheus metrics + Grafana dashboards (p95, blocks, cost)

Branch: issue/18-metrics-grafana

Build

Prometheus metrics:

request count by tenant/provider/model/decision

latency histogram (supports p50/p95/p99)

policy denies counter by reason

cost counter/gauge by tenant/model

cache hit ratio

Add Prometheus scrape config + Grafana dashboards JSON in repo.

Fulfillment criteria

GET /metrics exposes valid Prometheus format.

Grafana dashboard shows:

p95 latency panel

blocked policy rate panel

cost-per-request and total cost panels

Dashboards load via compose with no manual edits.

Issue 19 — Langfuse integration (traces + prompt metadata)

Branch: issue/19-langfuse

Build

Add optional Langfuse logging:

trace per request_id

attach model, tenant, decision, latency, token usage, cost

store redacted prompt/response if configured

Compose includes Langfuse (or documented external config).

Fulfillment criteria

When enabled, a request appears in Langfuse with correct metadata.

When disabled, no Langfuse dependency required to run.

Issue 20 — promptfoo regression suite (policy + routing)

Branch: issue/20-promptfoo-suite

Build

Add promptfoo/ with:

test cases that assert:

deny cases (blocked model, banned term)

allow case routes to mock provider

redaction occurs in outputs

Add promptfoo run to CI (can run against docker compose gateway).

Fulfillment criteria

promptfoo eval passes locally and in CI.

Failing policy/regression blocks CI.

Issue 21 — Load tests + performance SLO enforcement (mock provider)

Branch: issue/21-load-tests-slo

Build

Add load tests (Locust or k6):

target 50 RPS for 5 minutes against mock adapter

record p95/p99 gateway overhead latency

Add CI job that runs a shorter version (e.g., 60s) and fails if p95/p99 exceed thresholds.

Fulfillment criteria

A documented command runs the load test and outputs latency percentiles.

CI enforces: p95 ≤ 80ms, p99 ≤ 150ms (mock provider).

Issue 22 — CI pipeline (GitHub Actions) + security scanners

Branch: issue/22-ci-security-pipeline

Build

GitHub Actions workflows:

lint: ruff

typecheck: mypy

test: pytest

build: docker build

semgrep scan

trivy scan (image + filesystem)

gitleaks

promptfoo

Ensure caching for uv deps.

Fulfillment criteria

All checks run on PR and main.

Any failure blocks merge.

Security scan outputs are uploaded as artifacts or shown in logs.

Issue 23 — Sample client + examples (curl + Python)

Branch: issue/23-sample-client

Build

Add clients/:

python_client.py demonstrating:

calling /v1/chat/completions

handling deny reasons

showing request_id and metrics headers

curl_examples.sh

Document how to create a tenant key and run sample.

Fulfillment criteria

A new user can run compose, create a key, and successfully call the gateway in <10 minutes following README.

Issue 24 — Diagrams + security model + threat model

Branch: issue/24-docs-security-diagrams

Build

Add docs/ with:

architecture.md (data flow + components)

threat_model.md (STRIDE-style)

security_model.md (trust boundaries, secrets handling, audit integrity)

Mermaid diagrams:

sequence diagram of request flow

component diagram

DB schema diagram (or simplified ERD)

Fulfillment criteria

Docs are complete enough for a security review.

Diagrams render on GitHub (Mermaid) without external tooling.

Issue 25 — Provider adapters scaffold for Anthropic + Gemini (optional runtime)

Branch: issue/25-provider-scaffold-anthropic-gemini

Build

Implement adapter shells with normalized mapping and tests using mocked HTTP.

These adapters can be “disabled” unless env vars present.

Fulfillment criteria

Selecting each provider via config works and fails gracefully if credentials missing.

Unit tests validate normalization logic without real API calls.

Final “merge to main” acceptance checklist (must be true at end)

Compose environment runs: gateway + postgres + redis + opa + prometheus + grafana (+ langfuse optional).

make lint typecheck test passes.

CI passes on PR.

promptfoo suite passes.

Load test SLO passes (mock adapter).

Grafana dashboards show latency p95, policy denies, and cost-per-request.

Audit events are signed and chain-validated by tests.

No sensitive raw prompts are stored by default; redaction works and is tested.

Sample client works end-to-end.


# LLM Policy Gateway

A production-grade, multi-tenant LLM gateway that enforces policy and security controls between clients and model providers.

## Features

- OpenAI-compatible endpoint: `POST /v1/chat/completions`
- Tenant-scoped API key auth (`Authorization: Bearer` and `X-API-Key`)
- OPA/Rego policy enforcement before provider calls
- Pluggable providers: `mock`, `openai`, `anthropic`, `gemini`
- Request/response redaction pipeline with audit-safe persistence
- Signed, hash-chained audit events in Postgres
- Redis rate limiting and policy-gated response caching
- Prometheus metrics + Grafana dashboard
- OpenTelemetry instrumentation (FastAPI, httpx, SQLAlchemy)
- Optional Langfuse metadata logging
- Promptfoo regression suite + k6 load test
- CI security scans: Semgrep, Trivy, gitleaks

## Quickstart (Docker Compose)

1. Copy env file and set required values:

```bash
cp .env.example .env
```

2. Start the stack:

```bash
docker compose up --build
```

3. Create tenant + API key:

```bash
uv run python scripts/create_tenant_key.py create-tenant --name demo --label local
```

4. Call gateway:

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer <API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini","messages":[{"role":"user","content":"hello"}],"max_tokens":64}'
```

## Local development

```bash
uv sync --group dev
make lint
make typecheck
make test
make run
```

## Core endpoints

- `GET /healthz`
- `GET /readyz`
- `GET /metrics`
- `POST /v1/chat/completions`

## Policy and redaction behavior

- OPA receives tenant, endpoint, model, request params, and redaction signal metadata.
- Denied decisions return `403` and never call provider adapters.
- By default, raw sensitive content is not stored in audits; only redacted payloads are persisted.

## Observability

- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000` (`admin/admin`)
- OTel collector: `http://localhost:4317` (gRPC)

## Langfuse

Langfuse is optional and disabled by default (`LANGFUSE_ENABLED=false`).
You can point to an external Langfuse instance by setting:

- `LANGFUSE_HOST`
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`

## Regression and performance

- Promptfoo: `make promptfoo`
- Policy tests: `make policy-test`
- Load tests (k6): `make loadtest`

## Security model docs

See:

- `docs/architecture.md`
- `docs/security_model.md`
- `docs/threat_model.md`
# Architecture

## Component diagram

```mermaid
flowchart LR
    C[Client SDK / App] --> G[FastAPI Gateway]
    G --> A[Auth: Tenant API Key]
    A --> RL[Redis Rate Limiter]
    RL --> O[OPA Policy Decision]
    O --> P[Provider Adapter]
    P --> LP[(LLM Provider)]
    P --> R[Redaction Pipeline]
    R --> AU[(Postgres Audit Events)]
    G --> M[/Metrics Endpoint/]
    G --> T[OTel Traces]
    M --> PR[(Prometheus)]
    PR --> GR[(Grafana)]
```

## Request sequence

```mermaid
sequenceDiagram
    participant Client
    participant Gateway
    participant DB as Postgres
    participant Redis
    participant OPA
    participant Provider

    Client->>Gateway: POST /v1/chat/completions
    Gateway->>DB: Validate API key hash + tenant
    Gateway->>Redis: Rate-limit check
    Gateway->>OPA: policy input
    OPA-->>Gateway: allow/deny + mutations
    alt deny
      Gateway-->>Client: 403 + reasons
    else allow
      Gateway->>Redis: optional cache lookup
      alt cache hit
        Gateway-->>Client: cached redacted response
      else cache miss
        Gateway->>Provider: normalized request
        Provider-->>Gateway: provider response + usage
        Gateway->>Gateway: redact response
        Gateway->>DB: signed audit write (hash-chain)
        Gateway->>Redis: optional cache set
        Gateway-->>Client: OpenAI-compatible response
      end
    end
```

## Data model (simplified)

```mermaid
erDiagram
    tenants ||--o{ api_keys : has
    tenants ||--o{ audit_events : has

    tenants {
      string id PK
      string name
      string status
      datetime created_at
    }

    api_keys {
      string id PK
      string tenant_id FK
      string key_prefix
      string key_hash
      string label
      datetime created_at
      datetime revoked_at
    }

    audit_events {
      string id PK
      string tenant_id FK
      string request_id
      datetime timestamp
      string provider
      string model
      string policy_decision
      json policy_reasons
      json redaction_summary
      json request_redacted
      json response_redacted
      json token_usage
      float cost_usd
      int latency_ms
      string prev_hash
      string event_hash
      string signature
    }
```
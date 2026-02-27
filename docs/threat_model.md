# Threat Model (STRIDE)

## Scope

Gateway API, auth pipeline, policy engine integration, provider routing, audit storage, and observability endpoints.

## STRIDE analysis

| Category | Threat | Mitigation |
|---|---|---|
| Spoofing | Stolen tenant key used to impersonate tenant | Argon2 key hashing, key revocation, tenant status checks |
| Tampering | Audit row edited in DB | Event hash + HMAC signature + prev-hash chain validation |
| Repudiation | Actor denies sending request | Request ID correlation, signed audit records, structured metadata |
| Information Disclosure | Sensitive prompt text leaks via logs/audits | Redaction pipeline, metadata-only logging, redacted persistence default |
| Denial of Service | High-rate abuse or expensive prompts | Tenant rate limiting, token caps via policy, provider timeout |
| Elevation of Privilege | Tenant bypasses policy to use blocked model | OPA decision enforced pre-provider, deny reasons tracked in metrics |

## Additional risks

- OPA unavailable: configurable fail-closed or fail-open behavior.
- Redis unavailable: rate-limit/cache can degrade service quality.
- Provider API drift: adapter normalization tests guard schema mismatches.

## Security test coverage

- Auth tests: missing/invalid/revoked/valid key behavior.
- Policy tests: allow/deny scenarios and OPA-unavailable behavior.
- Redaction tests: sensitive pattern replacement and persisted-safe payloads.
- Audit tests: signature integrity and chain tamper detection.

## Residual risks

- Regex redaction can miss edge-case secrets (intentional basic baseline).
- External provider compromise is outside gateway trust boundary.
- Operational controls (WAF, key rotation cadence, secret manager) depend on deployment.
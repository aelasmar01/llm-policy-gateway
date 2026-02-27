package gateway

default blocked_models := {"gpt-4o-unsafe", "gpt-jailbreak"}
default tenant_max_tokens := 512
default tenant_rate_limit := 120
default tenant_cache_allowed := false

tenant_overrides := {
  "tenant-premium": {
    "max_tokens": 2048,
    "rate_limit_rpm": 600,
    "cache_allowed": true,
  },
  "tenant-strict": {
    "max_tokens": 256,
    "rate_limit_rpm": 60,
    "cache_allowed": false,
  },
}

max_tokens_for_tenant := cap if {
  override := tenant_overrides[input.tenant_id]
  cap := override.max_tokens
} else := tenant_max_tokens

rate_limit_for_tenant := rpm if {
  override := tenant_overrides[input.tenant_id]
  rpm := override.rate_limit_rpm
} else := tenant_rate_limit

cache_allowed_for_tenant := allowed if {
  override := tenant_overrides[input.tenant_id]
  allowed := override.cache_allowed
} else := tenant_cache_allowed

deny_reasons contains "model_blocked" if {
  blocked_models[input.model]
}

deny_reasons contains "max_tokens_exceeded" if {
  input.requested_params.max_tokens > max_tokens_for_tenant
}

deny_reasons contains "banned_terms_detected" if {
  input.prompt_metadata.banned_term_hits > 0
}

allow := count(deny_reasons) == 0

result := {
  "allow": allow,
  "reasons": sort([r | r := deny_reasons[_]]),
  "mutations": {
    "model": input.model,
    "max_tokens": min([input.requested_params.max_tokens, max_tokens_for_tenant]),
    "cache_allowed": cache_allowed_for_tenant,
    "rate_limit_rpm": rate_limit_for_tenant,
    "redact_request": object.get(input.redaction_signals, "api_key_like", 0) > 0,
  },
}
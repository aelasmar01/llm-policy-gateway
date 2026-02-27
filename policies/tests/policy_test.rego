package gateway_test

import data.gateway

base_input := {
  "tenant_id": "tenant-default",
  "endpoint": "/v1/chat/completions",
  "model": "gpt-4o-mini",
  "prompt_metadata": {
    "message_count": 2,
    "banned_term_hits": 0,
  },
  "requested_params": {
    "max_tokens": 128,
    "temperature": 0.4,
  },
  "redaction_signals": {
    "email": 0,
    "phone": 0,
    "ssn": 0,
    "api_key_like": 0,
  },
}

test_allow_default {
  result := gateway.result with input as base_input
  result.allow
  count(result.reasons) == 0
  result.mutations.rate_limit_rpm == 120
}

test_allow_premium_cache {
  custom := object.union(base_input, {"tenant_id": "tenant-premium"})
  result := gateway.result with input as custom
  result.allow
  result.mutations.cache_allowed
  result.mutations.rate_limit_rpm == 600
}

test_deny_blocked_model {
  custom := object.union(base_input, {"model": "gpt-4o-unsafe"})
  result := gateway.result with input as custom
  not result.allow
  result.reasons[_] == "model_blocked"
}

test_deny_banned_terms {
  custom := object.union(base_input, {
    "prompt_metadata": {
      "message_count": 1,
      "banned_term_hits": 1,
    },
  })
  result := gateway.result with input as custom
  not result.allow
  result.reasons[_] == "banned_terms_detected"
}

test_deny_token_cap {
  custom := object.union(base_input, {
    "requested_params": {
      "max_tokens": 9999,
      "temperature": 0.4,
    },
  })
  result := gateway.result with input as custom
  not result.allow
  result.reasons[_] == "max_tokens_exceeded"
}
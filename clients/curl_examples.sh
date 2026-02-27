#!/usr/bin/env bash
set -euo pipefail

BASE_URL=${1:-http://localhost:8000}
API_KEY=${2:-}

if [[ -z "$API_KEY" ]]; then
  echo "Usage: $0 <base_url> <api_key>"
  exit 1
fi

curl -sS -X POST "$BASE_URL/v1/chat/completions" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o-mini",
    "messages": [{"role":"user","content":"hello from curl"}],
    "max_tokens": 64
  }' | jq .

curl -sS -X POST "$BASE_URL/v1/chat/completions" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o-unsafe",
    "messages": [{"role":"user","content":"should be blocked"}],
    "max_tokens": 64
  }' | jq .
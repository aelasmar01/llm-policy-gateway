from __future__ import annotations

import os

import httpx


def main() -> None:
    base_url = os.getenv("GATEWAY_URL", "http://localhost:8000")
    api_key = os.getenv("GATEWAY_API_KEY", "")
    if not api_key:
        raise RuntimeError("Set GATEWAY_API_KEY environment variable")

    payload = {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": "hello from python client"}],
        "max_tokens": 64,
        "temperature": 0.2,
    }

    headers = {"Authorization": f"Bearer {api_key}"}
    with httpx.Client(base_url=base_url, timeout=30) as client:
        response = client.post("/v1/chat/completions", json=payload, headers=headers)

    print("status:", response.status_code)
    print("request_id:", response.headers.get("X-Request-ID"))
    print("rate_limit_remaining:", response.headers.get("X-RateLimit-Remaining"))
    print("cache:", response.headers.get("X-Cache"))

    body = response.json()
    if response.status_code == 403:
        print("deny_reasons:", body.get("error", {}).get("details", {}).get("reasons", []))
    else:
        print("assistant:", body["choices"][0]["message"]["content"])


if __name__ == "__main__":
    main()

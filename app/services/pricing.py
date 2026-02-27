from __future__ import annotations

import json
from dataclasses import dataclass

from app.core.settings import Settings


@dataclass(slots=True)
class PriceResult:
    model: str
    total_tokens: int
    cost_usd: float


def calculate_cost(settings: Settings, model: str, total_tokens: int) -> PriceResult:
    try:
        table = json.loads(settings.pricing_table_json)
    except json.JSONDecodeError:
        table = {}

    price_per_token = float(table.get(model, 0.0))
    cost = round(price_per_token * total_tokens, 8)
    return PriceResult(model=model, total_tokens=total_tokens, cost_usd=cost)

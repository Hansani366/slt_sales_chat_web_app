"""Daily record of LLM tokens and cost (FR-035 and ISD-011)."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from . import config
from .db import SessionLocal, is_postgres
from .models import UsageCost


def today() -> date:
    return datetime.now(ZoneInfo(config.TIMEZONE)).date()


def _prices(model_name: str) -> tuple[float, float]:
    """USD per 1 million input and output tokens. Any other model name gets the answer prices."""
    if model_name.removeprefix("models/") == config.ROUTER_MODEL:
        return config.ROUTER_PRICE_IN, config.ROUTER_PRICE_OUT
    return config.ANSWER_PRICE_IN, config.ANSWER_PRICE_OUT


def cost_of(usage_by_model: dict[str, dict]) -> tuple[int, int, float]:
    tokens_in = tokens_out = 0
    cost = 0.0
    for model_name, usage in usage_by_model.items():
        t_in = int(usage.get("input_tokens", 0))
        t_out = int(usage.get("output_tokens", 0))
        price_in, price_out = _prices(model_name)
        tokens_in += t_in
        tokens_out += t_out
        cost += (t_in * price_in + t_out * price_out) / 1_000_000
    return tokens_in, tokens_out, cost


def record(usage_by_model: dict[str, dict]) -> None:
    """Add the tokens and cost of one answer to the row of today."""
    tokens_in, tokens_out, cost = cost_of(usage_by_model)
    if tokens_in == 0 and tokens_out == 0:
        return
    insert = pg_insert if is_postgres() else sqlite_insert
    stmt = insert(UsageCost).values(date=today(), tokens_in=tokens_in, tokens_out=tokens_out, cost_usd=cost)
    stmt = stmt.on_conflict_do_update(
        index_elements=[UsageCost.date],
        set_={
            "tokens_in": UsageCost.tokens_in + tokens_in,
            "tokens_out": UsageCost.tokens_out + tokens_out,
            "cost_usd": UsageCost.cost_usd + cost,
        },
    )
    with SessionLocal() as db, db.begin():
        db.execute(stmt)


def cost_today() -> float:
    with SessionLocal() as db:
        return float(db.scalar(select(UsageCost.cost_usd).where(UsageCost.date == today())) or 0.0)


def over_budget() -> bool:
    """The app stops answering for the day when the cost passes DAILY_COST_LIMIT_USD.

    This is a second guard. Also set a spend limit in Google AI Studio (ISD-011).
    """
    return config.DAILY_COST_LIMIT_USD > 0 and cost_today() >= config.DAILY_COST_LIMIT_USD

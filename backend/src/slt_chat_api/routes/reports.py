"""Usage reports for the sales manager (FR-035 to FR-037).

The sales manager sees numbers and not chat text (ISD data rules).
"""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config, usage
from ..db import get_db
from ..models import Chat, Message, UsageCost, User
from ..schemas import as_aware
from ..security import require_role

router = APIRouter(prefix="/api/reports", tags=["reports"], dependencies=[Depends(require_role("sales_manager"))])

WEEKS = 8
DAYS = 30


class UserWeeks(BaseModel):
    user: str
    counts: list[int]  # one number per week in `weeks`


class CostDay(BaseModel):
    date: date
    tokens_in: int
    tokens_out: int
    cost_usd: float


class TopProduct(BaseModel):
    title: str
    answers: int


class Summary(BaseModel):
    weeks: list[date]  # the Monday of each week
    chats_per_user: list[UserWeeks]
    cost_per_day: list[CostDay]
    cost_today_usd: float
    daily_limit_usd: float
    top_products: list[TopProduct]


def _local_date(value: datetime) -> date:
    return as_aware(value).astimezone(ZoneInfo(config.TIMEZONE)).date()


@router.get("/summary", response_model=Summary)
def summary(db: Session = Depends(get_db)):
    today = usage.today()
    this_monday = today - timedelta(days=today.weekday())
    weeks = [this_monday - timedelta(weeks=n) for n in range(WEEKS - 1, -1, -1)]
    since = datetime.combine(weeks[0], datetime.min.time(), tzinfo=ZoneInfo(config.TIMEZONE)).astimezone(timezone.utc)

    # FR-036: chats per user per week
    counts: dict[int, Counter] = defaultdict(Counter)
    for user_id, created in db.execute(select(Chat.user_id, Chat.created_at).where(Chat.created_at >= since)):
        d = _local_date(created)
        counts[user_id][d - timedelta(days=d.weekday())] += 1
    users = db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.email)).all()
    chats_per_user = [
        UserWeeks(user=u.full_name or u.email, counts=[counts[u.id][w] for w in weeks]) for u in users
    ]

    # FR-035: LLM tokens and cost per day
    first_day = today - timedelta(days=DAYS - 1)
    rows = db.scalars(select(UsageCost).where(UsageCost.date >= first_day).order_by(UsageCost.date)).all()
    cost_per_day = [CostDay(date=r.date, tokens_in=r.tokens_in, tokens_out=r.tokens_out, cost_usd=round(r.cost_usd, 4)) for r in rows]

    # FR-037: the documents that answers used most in the last 8 weeks
    top = Counter()
    for (sources,) in db.execute(
        select(Message.sources).where(Message.sender == "agent", Message.created_at >= since)
    ):
        for s in sources or []:
            top[s.get("title", "")] += 1
    top_products = [TopProduct(title=t, answers=n) for t, n in top.most_common(10) if t]

    return Summary(
        weeks=weeks,
        chats_per_user=chats_per_user,
        cost_per_day=cost_per_day,
        cost_today_usd=round(usage.cost_today(), 4),
        daily_limit_usd=config.DAILY_COST_LIMIT_USD,
        top_products=top_products,
    )

import datetime
from typing import List, Optional, Tuple
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Medal, UserMedal, TotalStatistic, User


async def get_all_medals(session: AsyncSession, only_active: bool = False) -> List[Medal]:
    stmt = select(Medal).order_by(Medal.category, Medal.id)
    if only_active:
        stmt = stmt.where(Medal.active == True)
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def get_medal_by_code(session: AsyncSession, code: str) -> Optional[Medal]:
    res = await session.execute(select(Medal).where(Medal.code == code))
    return res.scalar_one_or_none()


async def add_medal(session: AsyncSession, medal: Medal) -> Medal:
    session.add(medal)
    await session.flush()
    return medal


async def award_user_medal(
    session: AsyncSession, user_id: int, medal_id: int, comment: Optional[str] = None
) -> UserMedal:
    um = UserMedal(user_id=user_id, medal_id=medal_id, comment=comment)
    session.add(um)
    await session.flush()
    return um


async def has_user_medal(session: AsyncSession, user_id: int, medal_id: int) -> bool:
    stmt = select(UserMedal.id).where(
        and_(UserMedal.user_id == user_id, UserMedal.medal_id == medal_id)
    ).limit(1)
    res = await session.execute(stmt)
    return res.scalar_one_or_none() is not None


async def get_user_medals(session: AsyncSession, user_id: int) -> List[UserMedal]:
    stmt = (
        select(UserMedal)
        .options(selectinload(UserMedal.medal))
        .where(UserMedal.user_id == user_id)
        .order_by(UserMedal.awarded_at.desc())
    )
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def get_weekly_top(session: AsyncSession, since: datetime.datetime) -> List[Tuple[int, int, int]]:
    """
    Возвращает список (user_id, кол-во полученных за неделю медалей/дней, сумма кликов из total_statistic).
    Для недельного рейтинга используем UserMedal за последние 7 дней + TotalStatistic.
    """
    stmt = (
        select(
            UserMedal.user_id,
            func.count(func.distinct(func.date(UserMedal.awarded_at))).label("active_days")
        )
        .where(UserMedal.awarded_at >= since)
        .group_by(UserMedal.user_id)
    )
    res = await session.execute(stmt)
    return [(row.user_id, row.active_days, 0) for row in res.all()]


async def upsert_total_stat(
    session: AsyncSession, user_id: int, motive: str, add_clicks: int, add_medals: int = 0
) -> TotalStatistic:
    stmt = select(TotalStatistic).where(
        and_(TotalStatistic.user_id == user_id, TotalStatistic.motive == motive)
    )
    res = await session.execute(stmt)
    stat = res.scalar_one_or_none()

    now = datetime.datetime.now()
    if not stat:
        stat = TotalStatistic(
            user_id=user_id,
            motive=motive,
            total_clicks=add_clicks,
            total_medals=add_medals,
            days_active=1,
            last_update=now,
        )
        session.add(stat)
    else:
        if stat.last_update and stat.last_update.date() < now.date() and add_clicks > 0:
            stat.days_active += 1
        stat.total_clicks += add_clicks
        stat.total_medals += add_medals
        stat.last_update = now

    await session.flush()
    return stat


async def get_user_totals_summary(session: AsyncSession, user_id: int) -> Tuple[int, int]:
    """Возвращает (сумма total_clicks по всем мотивам, макс days_active)."""
    stmt = select(
        func.coalesce(func.sum(TotalStatistic.total_clicks), 0),
        func.coalesce(func.max(TotalStatistic.days_active), 0),
    ).where(TotalStatistic.user_id == user_id)
    res = await session.execute(stmt)
    row = res.one()
    return int(row[0]), int(row[1])


async def get_all_time_leaderboard(session: AsyncSession) -> List[Tuple[int, int, int]]:
    """
    Возвращает список (user_id, total_clicks, medals_count) для всех активных пользователей.
    """
    clicks_subq = (
        select(
            TotalStatistic.user_id,
            func.coalesce(func.sum(TotalStatistic.total_clicks), 0).label("clicks")
        )
        .group_by(TotalStatistic.user_id)
        .subquery()
    )

    medals_subq = (
        select(
            UserMedal.user_id,
            func.count(UserMedal.id).label("medals")
        )
        .group_by(UserMedal.user_id)
        .subquery()
    )

    stmt = (
        select(
            User.id,
            func.coalesce(clicks_subq.c.clicks, 0).label("total_clicks"),
            func.coalesce(medals_subq.c.medals, 0).label("total_medals"),
        )
        .outerjoin(clicks_subq, User.id == clicks_subq.c.user_id)
        .outerjoin(medals_subq, User.id == medals_subq.c.user_id)
        .where(User.deleted == False)
    )
    res = await session.execute(stmt)
    return [(int(r.id), int(r.total_clicks), int(r.total_medals)) for r in res.all()]

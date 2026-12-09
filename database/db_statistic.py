import logging
from datetime import date
from typing import Sequence

from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from database.models import DayStatistic, TotalStatistic, User

logger = logging.getLogger(__name__)


async def new_event(session: AsyncSession, event: DayStatistic):
    """Добавить новое событие в статистику."""
    session.add(event)
    # Используем flush, чтобы получить ID события, если нужно,
    # но окончательный commit сделает Database._safe_execute
    await session.flush()


async def get_all(session: AsyncSession, only_statistical: bool = False) -> Sequence[DayStatistic]:
    """Получить всю статистику или только важные (statistical) события."""
    stmt = select(DayStatistic)
    if only_statistical:
        stmt = stmt.where(DayStatistic.statistical == True)

    result = await session.execute(stmt)
    return result.scalars().all()


async def get_user(session: AsyncSession, user_id: int) -> Sequence[DayStatistic]:
    """Получить все события конкретного пользователя."""
    stmt = select(DayStatistic).where(DayStatistic.user_id == user_id)
    result = await session.execute(stmt)
    return result.scalars().all()


async def clear_all(session: AsyncSession):
    # 1. Группируем дневную статистику по пользователю и мотиву
    stmt = (
        select(
            DayStatistic.user_id,
            DayStatistic.motive,
            func.sum(DayStatistic.clicks).label("day_clicks")
        )
        .group_by(DayStatistic.user_id, DayStatistic.motive)
    )
    day_results = (await session.execute(stmt)).all()

    for row in day_results:
        # 2. Ищем запись в "большой" таблице (TotalStatistic)
        total_entry = (await session.execute(
            select(TotalStatistic).filter_by(user_id=row.user_id, motive=row.motive)
        )).scalar_one_or_none()

        # 3. Берем медали из профиля пользователя
        user_obj = await session.get(User, row.user_id)
        medals_count = 0
        if user_obj and isinstance(user_obj.user_medals, list):
            medals_count = len(user_obj.user_medals)

        if total_entry:
            # Обновляем существующую запись
            total_entry.total_clicks += row.day_clicks
            total_entry.total_medals = medals_count

            # Если последний сброс был НЕ сегодня, добавляем +1 к дням активности
            if total_entry.last_update.date() < date.today():
                total_entry.days_active += 1
        else:
            # Создаем новую запись для этого мотива
            new_total = TotalStatistic(
                user_id=row.user_id,
                motive=row.motive,
                total_clicks=row.day_clicks,
                total_medals=medals_count,
                days_active=1
            )
            session.add(new_total)

    # 4. Очищаем дневную таблицу
    await session.execute(delete(DayStatistic))

    # Возвращаем True для подтверждения успеха
    return True


async def get_total_statistics(session: AsyncSession, limit: int = 50) -> Sequence[TotalStatistic]:
    """
    Получить глобальную статистику всех пользователей.
    Сортировка по количеству кликов (от большего к меньшему).
    """
    stmt = (
        select(TotalStatistic)
        .options(joinedload(TotalStatistic.user))  # Предзагрузка юзера для шаблона
        .order_by(TotalStatistic.total_clicks.desc())
        .limit(limit)
    )

    result = await session.execute(stmt)
    return result.scalars().all()


async def get_user_total_stats(session: AsyncSession, user_id: int) -> Sequence[TotalStatistic]:
    """Получить статистику по всем мотивам для конкретного пользователя."""
    stmt = (
        select(TotalStatistic)
        .where(TotalStatistic.user_id == user_id)
        .order_by(TotalStatistic.total_clicks.desc())
    )

    result = await session.execute(stmt)
    return result.scalars().all()


'''async def clear_all(session: AsyncSession):
    """Полная очистка таблицы статистики (например, раз в сутки)."""
    stmt = delete(DayStatistic)
    await session.execute(stmt)
    await session.flush()
'''

import logging
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Group

logger = logging.getLogger(__name__)


async def get_all(session: AsyncSession) -> Sequence[Group]:
    """
    Получить все группы.
    Добавлена сортировка по id (или замени на .name, если нужно по алфавиту).
    """
    stmt = select(Group).order_by(Group.name)
    result = await session.execute(stmt)
    return result.scalars().all()


async def get(session: AsyncSession, group_id: int | str) -> Group | None:
    """Поиск кнопки по ID или по имени."""
    search_attr = 'id' if isinstance(group_id, int) else 'name'
    stmt = select(Group).filter_by(**{search_attr: group_id})

    result = await session.execute(stmt)
    group = result.scalars().first()
    if not group:
        logger.error(f"В БД не найдена группа {group_id}")
    return group


async def set_value(session: AsyncSession, group_id: int | str, attr_name: str, attr_value) -> bool:
    """Универсальное обновление атрибута."""
    # Используем наш метод get, чтобы найти объект
    group = await get(session, group_id)
    if not group:
        return False

    try:
        setattr(group, attr_name, attr_value)
        await session.flush()
        return True
    except Exception as e:
        logger.error(f"Ошибка при записи {attr_name}: {e}")
        return False


async def add(session: AsyncSession, new_group: Group) -> bool:
    """Добавление новой кнопки."""
    session.add(new_group)
    await session.flush()
    return True

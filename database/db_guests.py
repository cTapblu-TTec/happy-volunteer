import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Guest, User

logger = logging.getLogger(__name__)


def create_user_by_guest(guest: Guest) -> User:
    return User(
        vk_id=guest.vk_id,
        vk_first_name=guest.vk_first_name,
        vk_last_name=guest.vk_last_name,
        tg_id=guest.tg_id,
        tg_user_name=guest.tg_user_name,
        tg_last_name=guest.tg_last_name,
        tg_first_name=guest.tg_first_name,
        name=guest.name
    )


def create_guest_by_user(user: User) -> Guest:
    return Guest(
        vk_id=user.vk_id,
        vk_first_name=user.vk_first_name,
        vk_last_name=user.vk_last_name,
        tg_id=user.tg_id,
        tg_user_name=user.tg_user_name,
        tg_last_name=user.tg_last_name,
        tg_first_name=user.tg_first_name,
        name=user.name
    )


async def add_new(session: AsyncSession, new_user: User):
    """Добавляет нового гостя (с защитой от дубликатов по tg_id и vk_id)."""
    if new_user.tg_id:
        stmt = select(Guest).filter_by(tg_id=new_user.tg_id)
        if (await session.execute(stmt)).scalars().first():
            return

    if new_user.vk_id:
        stmt = select(Guest).filter_by(vk_id=new_user.vk_id)
        if (await session.execute(stmt)).scalars().first():
            return

    guest = create_guest_by_user(new_user)
    session.add(guest)
    await session.flush()


async def delete(session: AsyncSession, guest_id: int):
    """Удаление гостя по первичному ключу id (подходит и для TG, и для VK)."""
    stmt = select(Guest).filter_by(id=guest_id)
    result = await session.execute(stmt)
    guest = result.scalars().first()

    if guest:
        await session.delete(guest)
        await session.flush()


async def get_all(session: AsyncSession) -> list[Guest]:
    """Получить всех гостей."""
    stmt = select(Guest)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get(session: AsyncSession, attr, attr_name: str = 'id') -> Guest | None:
    """Универсальный поиск гостя."""
    if not hasattr(Guest, attr_name):
        logger.error(f"Попытка поиска по несуществующему полю {attr_name} в модели Guest")
        return None

    stmt = select(Guest).filter_by(**{attr_name: attr})
    result = await session.execute(stmt)
    return result.scalars().first()

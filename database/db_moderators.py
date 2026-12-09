import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from database.models import Moderator

logger = logging.getLogger(__name__)


async def get_id_all(session: AsyncSession) -> list[int] | None:
    """Получить список ID всех записей модераторов."""
    stmt = select(Moderator)
    result = await session.execute(stmt)
    # Используем List Comprehension — это быстрее и короче
    return [moder.user_id for moder in result.scalars().all()]


async def get_all(session: AsyncSession) -> list[Moderator] | None:
    """Получить список ID всех записей модераторов."""
    stmt = select(Moderator)
    result = await session.execute(stmt)
    # Используем List Comprehension — это быстрее и короче
    return [moder for moder in result.scalars().all()]


async def get(session: AsyncSession, user_id: int) -> Moderator | None:
    """Найти модератора по его первичному ключу (user_id)."""
    return await session.get(Moderator, user_id)


async def set_value(session: AsyncSession, moder_id: int, attr_name: str, attr_value: bool) -> bool:
    """Обновление атрибута."""
    # Используем наш метод get, чтобы найти объект
    moder = await get(session, moder_id)
    if not moder:
        return False

    try:
        setattr(moder, attr_name, attr_value)
        await session.flush()
        return True
    except Exception as e:
        logger.error(f"Ошибка при записи {attr_name}: {e}")
        return False


async def add_new(session: AsyncSession, user_id: int) -> bool:
    """Назначить пользователя модератором."""
    moder = Moderator(user_id=user_id)
    session.add(moder)
    # Мы убрали commit(), теперь за него отвечает Database._safe_execute
    await session.flush()
    return True


async def list_tg_id(session: AsyncSession) -> list[int]:
    """
    Получить список Telegram ID всех модераторов.
    Используем жадную загрузку (joinedload), чтобы не было ошибки LazyLoading.
    """
    stmt = select(Moderator).options(joinedload(Moderator.user))
    result = await session.execute(stmt)
    moders = result.scalars().all()

    # Собираем tg_id из связанной модели User
    return [moder.user.tg_id for moder in moders if moder.user and moder.user.tg_id]
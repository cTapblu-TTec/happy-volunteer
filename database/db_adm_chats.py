import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AdmChat

logger = logging.getLogger(__name__)


async def write_chat(session: AsyncSession, upd_chat: AdmChat) -> AdmChat:
    """
    Универсальный метод записи/обновления чата.
    Использует merge для автоматического апдейта существующих строк.
    """
    merged_chat = await session.merge(upd_chat)
    await session.flush()
    return merged_chat


async def update_dict(session: AsyncSession, chat_id: int, dict_attr_values: dict):
    """Обновление нескольких атрибутов сразу по ID чата."""
    chat = await session.get(AdmChat, chat_id)

    if not chat:
        # Если чата нет, создаем новый с переданными параметрами
        chat = AdmChat(chat_id=chat_id, **dict_attr_values)
        session.add(chat)
    else:
        # Если есть, обновляем атрибуты
        for attr, value in dict_attr_values.items():
            if hasattr(chat, attr):
                setattr(chat, attr, value)

    await session.flush()


async def update(session: AsyncSession, chat_id: int, attr: str, value):
    """Обновление одного атрибута."""
    await update_dict(session, chat_id, {attr: value})


async def get_all(session: AsyncSession) -> list[AdmChat]:
    """Получить все админ-чаты."""
    stmt = select(AdmChat)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get(session: AsyncSession, chat_id: int) -> AdmChat:
    """
    Получить чат по ID. Если не найден — возвращает новый объект
    (но не сохраняет его в БД до явного вызова записи).
    """
    chat = await session.get(AdmChat, chat_id)
    if chat is None:
        return AdmChat(chat_id=chat_id)
    return chat

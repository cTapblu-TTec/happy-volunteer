import logging

from sqlalchemy.ext.asyncio import AsyncSession

from database.models import TgFileId

logger = logging.getLogger(__name__)


async def add_file(session: AsyncSession, new_file: TgFileId) -> int:
    """
    Добавляет новый ID файла Telegram в базу.
    Возвращает первичный ключ (id) созданной записи.
    """
    session.add(new_file)
    # Используем flush, чтобы БД присвоила ID, но не фиксируем транзакцию (commit в Database)
    await session.flush()

    # После flush объект в памяти уже содержит свой ID из базы
    return new_file.id


async def get_file(session: AsyncSession, tg_id: int) -> TgFileId | None:
    """
    Получить объект файла по его внутреннему ID.
    """
    return await session.get(TgFileId, tg_id)

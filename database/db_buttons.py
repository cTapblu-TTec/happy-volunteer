import logging

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from database.models import Button

logger = logging.getLogger(__name__)


async def wr_buf(session: AsyncSession, upd_buttons: dict[str, Button]):
    """Массовое обновление кнопок из буфера."""
    for upd_butt in upd_buttons.values():
        await session.merge(upd_butt)
    await session.flush()


async def get_all(session: AsyncSession, only_active: bool = True):
    """Загрузка всех кнопок со всеми связанными данными (Eager Loading)."""
    stmt = select(Button).options(
        joinedload(Button.group_buttons),
        joinedload(Button.motive),
        joinedload(Button.work_file),
        joinedload(Button.shablon_file)
    )

    if only_active:
        stmt = stmt.where(Button.active == True)

    result = await session.execute(stmt)
    # unique() обязателен при использовании joinedload (1-к-многим), 
    # чтобы не было дублей строк в результате.
    return result.unique().scalars().all()


async def add(session: AsyncSession, new_button: Button) -> bool:
    """Добавление новой кнопки."""
    session.add(new_button)
    await session.flush()
    return True


async def get(session: AsyncSession, butt_id: int | str) -> Button | None:
    """Поиск кнопки по ID или по имени."""
    search_attr = 'id' if isinstance(butt_id, int) else 'name'
    stmt = select(Button).filter_by(**{search_attr: butt_id})

    result = await session.execute(stmt)
    return result.scalars().first()


async def set_value(session: AsyncSession, button_id: int | str, attr_name: str, attr_value) -> bool:
    """Универсальное обновление атрибута кнопки."""
    # Используем наш метод get, чтобы найти объект
    button = await get(session, button_id)
    if not button:
        return False

    # Если мы пытаемся записать ID в поле связи, добавляем суффикс _id
    # Проверяем, есть ли такое имя в модели, и если нет, пробуем с _id
    if attr_name in ['work_file', 'shablon_file', 'motive'] and isinstance(attr_value, int):
        attr_name = f"{attr_name}_id"

    try:
        setattr(button, attr_name, attr_value)
        await session.flush()
        return True
    except Exception as e:
        logger.error(f"Ошибка при записи {attr_name}: {e}")
        return False


async def delete_btn(session: AsyncSession, butt_name: str) -> bool:
    # Мы создаем запрос на удаление по условию (имя кнопки)
    stmt = delete(Button).where(Button.name == butt_name)
    await session.execute(stmt)
    await session.flush()
    return True

import logging

from sqlalchemy import select, delete, insert
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import butt_in_group

logger = logging.getLogger(__name__)


async def set_value(session: AsyncSession, btn_id: int, gr_id: int) -> bool:
    # Используем .c для доступа к колонкам объекта Table
    query = select(butt_in_group).where(
        butt_in_group.c.buttons_id == btn_id,
        butt_in_group.c.groups_id == gr_id
    )

    try:
        result = await session.execute(query)
        exists = result.first()

        if exists:
            # Удаляем, если связь уже есть
            await session.execute(
                delete(butt_in_group).where(
                    butt_in_group.c.buttons_id == btn_id,
                    butt_in_group.c.groups_id == gr_id
                )
            )
        else:
            # Добавляем, если связи нет
            await session.execute(
                insert(butt_in_group).values(
                    buttons_id=btn_id,
                    groups_id=gr_id
                )
            )

        return True
    except Exception as e:
        logger.error(f"Ошибка при записи связи кнопки и группы: {e}")
        raise


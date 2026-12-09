import logging

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User

logger = logging.getLogger(__name__)


async def wr_buf(session: AsyncSession, upd_usrs: dict[str, User]):
    """Массовое обновление полей профиля из буфера (не затрагивая coins_balance)."""
    for upd_user in upd_usrs.values():
        if upd_user.id is None:
            continue
        stmt = (
            update(User)
            .where(User.id == upd_user.id)
            .values(
                name=upd_user.name,
                role=upd_user.role,
                rank=upd_user.rank,
                vk_id=upd_user.vk_id,
                vk_first_name=upd_user.vk_first_name,
                vk_last_name=upd_user.vk_last_name,
                tg_id=upd_user.tg_id,
                tg_user_name=upd_user.tg_user_name,
                tg_first_name=upd_user.tg_first_name,
                tg_last_name=upd_user.tg_last_name,
                child_name=upd_user.child_name,
                menu=upd_user.menu,
                last_button=upd_user.last_button,
                use_many_blocks=upd_user.use_many_blocks,
                menu_mess_id=upd_user.menu_mess_id,
            )
        )
        await session.execute(stmt)
    await session.flush()


async def add_new(session: AsyncSession, new_user: User) -> str:
    """Добавление нового пользователя или его восстановление."""
    existing_user = None

    if new_user.tg_id:
        result = await session.execute(select(User).filter_by(tg_id=new_user.tg_id))
        existing_user = result.scalars().first()
    elif new_user.vk_id:
        result = await session.execute(select(User).filter_by(vk_id=new_user.vk_id))
        existing_user = result.scalars().first()

    if existing_user:
        if existing_user.deleted:
            existing_user.deleted = False
            existing_user.name = new_user.name
            new_user.id = existing_user.id
            return "Пользователь восстановлен"
        new_user.id = existing_user.id
        return "Пользователь уже активен"

    session.add(new_user)
    await session.flush()
    return "Пользователь добавлен"


async def delete(session: AsyncSession, del_user: User) -> str:
    """Мягкое удаление (флаг deleted)."""
    user = None
    if del_user.id:
        user = (await session.execute(select(User).filter_by(id=del_user.id))).scalars().first()
    elif del_user.tg_id:
        user = (await session.execute(select(User).filter_by(tg_id=del_user.tg_id))).scalars().first()
    elif del_user.vk_id:
        user = (await session.execute(select(User).filter_by(vk_id=del_user.vk_id))).scalars().first()

    if not user or user.deleted:
        return "Пользователь не найден"

    user.deleted = True
    await session.flush()
    return "Пользователь удален"


async def get(session: AsyncSession, attr, attr_name: str) -> User | None:
    """Универсальный поиск пользователя по любому атрибуту."""
    stmt = select(User).filter_by(**{attr_name: attr})
    result = await session.execute(stmt)
    return result.scalars().first()


async def get_all(session: AsyncSession, only_active: bool = True) -> list[User]:
    """Получение всех пользователей (активных или всех сразу)."""
    stmt = select(User)
    if only_active:
        stmt = stmt.where(User.deleted == False)

    stmt = stmt.order_by(User.name)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_deleted(session: AsyncSession) -> list[User]:
    """Получение списка удаленных пользователей."""
    stmt = select(User).where(User.deleted == True).order_by(User.name)
    result = await session.execute(stmt)
    return list(result.scalars().all())

import asyncio
import logging
from contextlib import suppress

from aiogram.exceptions import TelegramAPIError

from config.config import bot
from database.models import Button
from database.storage import StorageProtocol

logger = logging.getLogger(__name__)

_user_menu_tasks = {}


async def delete_old_user_menu(storage: StorageProtocol, user_tg_id: int):
    """Удаляет старое инлайн-меню пользователя и очищает ID в базе."""
    user = await storage.get_user(tg_id=user_tg_id)
    if not user or not user.menu_mess_id:
        return

    msg_id = user.menu_mess_id
    user.menu_mess_id = None
    await storage.save_user(user)

    if user_tg_id in _user_menu_tasks:
        _user_menu_tasks[user_tg_id].cancel()
        _user_menu_tasks.pop(user_tg_id, None)

    async def _do_delete():
        await asyncio.sleep(0.5)
        with suppress(TelegramAPIError):
            await bot.delete_message(chat_id=user_tg_id, message_id=msg_id)

    asyncio.create_task(_do_delete())


async def create_user_menu(storage: StorageProtocol, user_tg_id: int, text: str, keyboard=None, timeout: int = 15):
    """Создает новое меню, предварительно удалив старое."""
    await delete_old_user_menu(storage, user_tg_id)

    try:
        msg = await bot.send_message(chat_id=user_tg_id, text=text, reply_markup=keyboard)

        user = await storage.get_user(tg_id=user_tg_id)
        if user:
            user.menu_mess_id = msg.message_id
            await storage.save_user(user)
            await _schedule_user_menu_delete(storage, user_tg_id, timeout)
    except TelegramAPIError as e:
        logger.error(f"Ошибка создания меню для {user_tg_id}: {e}")


async def _schedule_user_menu_delete(storage: StorageProtocol, user_tg_id: int, minutes: int):
    """Внутренний таймер очистки меню."""

    async def _waiter():
        await asyncio.sleep(minutes * 60)
        await delete_old_user_menu(storage, user_tg_id)
        _user_menu_tasks.pop(user_tg_id, None)

    if user_tg_id in _user_menu_tasks:
        _user_menu_tasks[user_tg_id].cancel()

    _user_menu_tasks[user_tg_id] = asyncio.create_task(_waiter())


async def button_is_available(storage: StorageProtocol, button: Button, user_name: str) -> bool:
    """Проверка: имеет ли пользователь право видеть и нажимать кнопку."""
    button_access = not button.hidden
    if button.allowed_users and user_name in button.allowed_users:
        button_access = True

    if not button_access:
        return False

    all_groups = await storage.get_all_groups()
    available_group_names = {
        g.name for g in all_groups
        if not g.hidden or (g.allowed_users and user_name in g.allowed_users)
    }

    if not button.group_buttons:
        return True

    return any(g.name in available_group_names for g in button.group_buttons)


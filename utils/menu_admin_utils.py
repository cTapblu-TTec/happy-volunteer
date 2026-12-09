import asyncio
import logging
from contextlib import suppress

from aiogram.exceptions import TelegramAPIError

from config.config import bot
from database.models import AdmChat
from utils.bot_utils import get_reply_kb

logger = logging.getLogger(__name__)

# Константы уровней меню
MENU_LEVELS = {
    'id_msg_lvl1': 1,
    'id_msg_lvl2': 2,
    'id_msg_lvl3': 3,
    'id_msg_lvl4': 4
}

# Хранилище задач на удаление, чтобы можно было отменить старый таймер при новом клике
_cleanup_tasks = {}


async def delete_old_message(chat: AdmChat, type_menu: str):
    """Безопасное удаление сообщения с задержкой, чтобы избежать конфликтов API."""

    async def del_mess():
        await asyncio.sleep(0.5)  # ТГ долго тупит при обращении к старому сообщению, делаем это с задержкой
        try:
            await bot.delete_message(chat_id=int(chat.chat_id), message_id=message_id)
        except TelegramAPIError:
            with suppress(TelegramAPIError):
                await bot.edit_message_text(chat_id=int(chat.chat_id), message_id=message_id, text='Сообщение удалено')

    message_id = getattr(chat, type_menu, None)
    if message_id is None: return
    setattr(chat, type_menu, None)
    asyncio.create_task(del_mess())
    return chat


async def delete_loue_level_menu(chat: AdmChat, type_menu: str):
    """Удаляет меню текущего уровня и все уровни ниже (вложенные)."""
    levels = MENU_LEVELS
    for level in levels:
        if levels[level] >= levels[type_menu]:
            await delete_old_message(chat, level)


async def create_level_menu(chat: AdmChat, type_menu: str, text: str, keyboard=None) -> AdmChat:
    """Создает новое меню на определенном уровне, удаляя вложенные подменю."""
    # Сначала чистим всё, что "ниже" или на этом же уровне
    await delete_loue_level_menu(chat, type_menu)

    try:
        msg = await bot.send_message(chat_id=chat.chat_id, text=text, reply_markup=keyboard)
        setattr(chat, type_menu, msg.message_id)
        # Запускаем таймер авто-очистки
        await schedule_cleanup(chat)
    except TelegramAPIError as e:
        logger.error(f"Ошибка создания меню {type_menu}: {e}")

    return chat


async def schedule_cleanup(chat: AdmChat, minutes: int = 10):
    """Планирует удаление всех админ-меню через N минут бездействия."""
    chat_id = chat.chat_id

    # Если уже есть запланированная задача — отменяем её (продлеваем жизнь меню)
    if chat_id in _cleanup_tasks:
        _cleanup_tasks[chat_id].cancel()

    async def _cleanup_after_timeout():
        await asyncio.sleep(minutes * 60)
        for level in MENU_LEVELS:
            await delete_old_message(chat, level)
        _cleanup_tasks.pop(chat_id, None)

    _cleanup_tasks[chat_id] = asyncio.create_task(_cleanup_after_timeout())


async def edit_admin_message(chat: AdmChat, type_menu: str, text: str = '⁣', keyboard=None):
    """Быстрое редактирование существующего меню."""
    message_id = getattr(chat, type_menu, None)
    if not message_id:
        return

    try:
        await bot.edit_message_text(
            chat_id=chat.chat_id,
            message_id=message_id,
            text=text,
            reply_markup=keyboard
        )
        # Продлеваем жизнь меню при редактировании
        await schedule_cleanup(chat)
    except TelegramAPIError:
        pass


async def create_system_kb(chat: AdmChat, mode: str, text: str):
    """Универсальное создание системных кнопок (Назад/Отмена)."""
    type_menu = 'id_msg_system'

    if mode == 'back':
        kb = get_reply_kb([['Назад', 'Админка']])
        chat.menu_back, chat.menu_cancel = True, False
    else:
        kb = get_reply_kb([['Отмена']])
        chat.menu_back, chat.menu_cancel = False, True

    await delete_old_message(chat, type_menu)
    msg = await bot.send_message(chat_id=chat.chat_id, text=text, reply_markup=kb)
    setattr(chat, type_menu, msg.message_id)
    return chat

import asyncio
import logging

from aiogram import types
from aiogram.types import BotCommandScopeAllPrivateChats, BotCommand, ReplyKeyboardMarkup
from aiogram.utils.keyboard import ReplyKeyboardBuilder

from config.config import bot, settings
from database.models import User, Guest
from database.storage import StorageProtocol

logger = logging.getLogger(__name__)


async def set_default_commands(storage: StorageProtocol):
    """Установка команд бота на основе групп из хранилища."""
    commands = [BotCommand(command="start", description="Главное меню")]

    all_groups = await storage.get_all_groups()
    active_groups = [g for g in all_groups if not g.hidden]
    for group in active_groups[:99]:
        if group.en_name:
            commands.append(BotCommand(
                command=group.en_name,
                description=group.name[:100]
            ))

    try:
        await bot.set_my_commands(commands=commands, scope=BotCommandScopeAllPrivateChats())
    except Exception as e:
        logger.error(f"Не удалось установить команды: {e}")


async def safe_tg_send(coro, timeout: float = 5.0):
    """Безопасный вызов любого метода Telegram API с таймаутом."""
    if not bot:
        return None
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except Exception as e:
        logger.warning(f"Telegram API недоступен при отправке сообщения/файла: {e}")
        return None


async def notify_admins(mess: str):
    """Уведомление списка администраторов."""
    admin_ids = set(settings.admins_list)
    admin_ids.add(settings.ADMIN_LOG_CHAT)

    for admin_id in admin_ids:
        try:
            asyncio.create_task(safe_tg_send(bot.send_message(admin_id, mess)))
        except Exception as e:
            logger.warning(f"Не удалось отправить уведомление админу {admin_id}: {e}")


def update_user_fields(from_user: types.User, user_obj: User) -> User:
    """Синхронизация данных профиля Telegram с объектом User."""
    user_obj.tg_id = from_user.id
    user_obj.tg_user_name = from_user.username
    user_obj.tg_first_name = from_user.first_name
    user_obj.tg_last_name = from_user.last_name
    return user_obj


def gen_name(user: User | Guest) -> str:
    """Формирование читаемого имени пользователя."""
    if user.tg_user_name:
        return user.tg_user_name

    full_name = f"{user.tg_first_name or ''} {user.tg_last_name or ''}".strip()
    return full_name if full_name else f"usr_{user.tg_id}"


def get_reply_kb(rows: list[list[str]]) -> ReplyKeyboardMarkup:
    """
    Универсальный строитель Reply-клавиатур.
    Принимает список строк: [['Кнопка 1', 'Кнопка 2'], ['Назад']]
    """
    builder = ReplyKeyboardBuilder()
    for row in rows:
        builder.row(*(types.KeyboardButton(text=btn) for btn in row))

    return builder.as_markup(resize_keyboard=True)


async def on_startup_notify():
    """Уведомление о запуске в лог-чат."""
    try:
        await bot.send_message(settings.ADMIN_LOG_CHAT, '🚀 Бот запущен и готов к работе')
    except Exception as e:
        logger.error(f"Ошибка стартового уведомления: {e}")


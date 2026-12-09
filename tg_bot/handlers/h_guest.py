import logging
from contextlib import suppress

from aiogram import Router, F
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message, CallbackQuery

from database.models import User, Guest
from database.storage import StorageProtocol
from tg_bot.filters.base_filters import FilterRole
from utils.bot_utils import gen_name
from utils.log import log

logger = logging.getLogger(__name__)
router = Router(name="guests")


async def process_guest_access(event: Message | CallbackQuery, storage: StorageProtocol, user: User):
    """Общая логика для всех обращений от гостей."""
    if not user.name:
        user.name = gen_name(user)

    existing_guest = await storage.get_guest(tg_id=user.tg_id)
    if not existing_guest:
        await storage.add_guest(Guest(
            name=user.name,
            tg_id=user.tg_id,
            tg_user_name=user.tg_user_name,
            tg_first_name=user.tg_first_name,
            tg_last_name=user.tg_last_name,
        ))

    deny_text = "⚠️ Извините, у вас нет доступа к функциям бота.\nОбратитесь к администратору."

    try:
        if isinstance(event, Message):
            await event.answer(deny_text)
            log_text = f"Гость (MSG): '{event.text}'"
        else:
            await event.message.answer(deny_text)
            await event.answer()
            log_text = f"Гость (CALL): '{event.data}'"

        await log.write(f"{log_text} | Юзер: {user.name} (ID: {user.tg_id})", user='admin')

    except TelegramAPIError as e:
        logger.warning(f"Не удалось ответить гостю {user.tg_id}: {e}")


@router.message(FilterRole('guest'))
async def guest_message_handler(message: Message, storage: StorageProtocol, user: User):
    """Ловим любые сообщения от гостей."""
    await process_guest_access(message, storage, user)


@router.callback_query(FilterRole('guest'))
async def guest_callback_handler(call: CallbackQuery, storage: StorageProtocol, user: User):
    """Ловим любые нажатия кнопок от гостей."""
    await process_guest_access(call, storage, user)


@router.message(F.chat.type.in_({"group", "supergroup"}))
async def group_chat_rejector(message: Message):
    """Вежливый отказ при попытке добавить бота в группу."""
    with suppress(TelegramAPIError):
        await message.answer('🤖 Бот работает только в личных сообщениях.')



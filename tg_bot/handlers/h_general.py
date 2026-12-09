import logging

from aiogram import Router
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from database.models import User
from database.storage import StorageProtocol
from tg_bot.filters.base_filters import CallFilter
from tg_bot.filters.user_filters import FilterForAskHowManyBlocks, FilterForGeneral
from general_work.general import general_handler
from utils.menu_user_utils import delete_old_user_menu, create_user_menu

logger = logging.getLogger(__name__)
router = Router(name="general")


@router.message(FilterForAskHowManyBlocks())
async def ask_how_many_blocks(message: Message, storage: StorageProtocol, user: User):
    """Хендлер вопроса 'Сколько блоков?' при нажатии на кнопку с настройкой выбора."""
    button_name = message.text
    text = f'<b>{button_name}</b> — сколько блоков выдать?'

    buttons = [
        InlineKeyboardButton(text=str(i), callback_data=f'ask_blocks/{button_name}/{i}')
        for i in range(1, 11)
    ]
    keyboard = InlineKeyboardMarkup(inline_keyboard=[buttons[0:5], buttons[5:10]])

    await create_user_menu(storage, user_tg_id=user.tg_id, text=text, keyboard=keyboard)


@router.callback_query(CallFilter(startswith='ask_blocks'))
async def user_blocks_callback(call: CallbackQuery, storage: StorageProtocol, user: User):
    """Обработка выбора количества блоков через инлайн-кнопку."""
    try:
        _, button_name, blocks_count = call.data.split('/')
        blocks = int(blocks_count)
    except (ValueError, IndexError) as e:
        logger.error(f"Ошибка парсинга callback данных: {call.data} - {e}")
        await call.answer("Ошибка выбора.")
        return

    await delete_old_user_menu(storage, user_tg_id=user.tg_id)
    await general_handler(text=button_name, storage=storage, user=user, blocks=blocks)
    await call.answer()


@router.message(FilterForGeneral())
async def process_general_button(message: Message, storage: StorageProtocol, user: User):
    """Обычное нажатие кнопки (без выбора количества или с 'Х' в тексте)."""
    await general_handler(text=message.text, storage=storage, user=user)



import logging

from aiogram import types, Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.models import User
from database.storage import StorageProtocol
from tg_bot.filters.base_filters import FilterRole
from utils.log import log
from utils.menu_admin_utils import create_system_kb

logger = logging.getLogger(__name__)
router = Router(name="separation")


async def build_groups_keyboard(user: User, storage: StorageProtocol) -> InlineKeyboardMarkup:
    """Генерирует инлайн-меню доступных групп кнопок."""
    builder = InlineKeyboardBuilder()

    all_groups = await storage.get_all_groups()
    available_groups = []
    for group in all_groups:
        is_visible = not group.hidden
        if not is_visible:
            if user.role == 'admin':
                is_visible = True
            elif group.allowed_users and user.name in group.allowed_users:
                is_visible = True

        if is_visible:
            available_groups.append(group)

    for group in available_groups:
        text = f"{group.name}"
        if group.specification:
            text += f" — {group.specification}"

        builder.row(InlineKeyboardButton(
            text=text,
            callback_data=f"menu_groups/{group.name}"
        ))

    return builder.as_markup()


@router.message(FilterRole(role='user'))
async def user_main_entry(message: types.Message, user: User, storage: StorageProtocol):
    """Точка входа для всех обычных сообщений пользователей."""
    keyboard = await build_groups_keyboard(user, storage)
    await message.answer(
        "👋 <b>Добро пожаловать!</b>\nВыберите подходящую группу кнопок:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )


@router.callback_query(FilterRole(role='user'))
async def user_callback_echo(call: types.CallbackQuery, state: FSMContext):
    """Ловушка для необработанных или устаревших колбэков."""
    await state.clear()

    if call.data != "Отмена":
        log_msg = f"⚠️ Необработанный Callback: '{call.data}'"
        await log.write(log_msg, user=call.from_user.username or str(call.from_user.id))
        await call.message.answer("Эта кнопка больше не активна или произошла ошибка.")
    else:
        await call.message.answer("Действие отменено.")

    await call.answer()


@router.message(F.text == 'Отмена')
async def admin_cancel_handler(message: types.Message, state: FSMContext, storage: StorageProtocol):
    """Глобальная команда 'Отмена' для администраторов и модераторов."""
    await state.clear()

    chat_id = message.chat.id
    chat_cfg = await storage.get_adm_chat(chat_id)

    if chat_cfg:
        await create_system_kb(chat=chat_cfg, mode='back', text="❌ Действие отменено")
        await storage.save_adm_chat(chat_cfg)

    await message.answer("Возвращаюсь в главное меню...")



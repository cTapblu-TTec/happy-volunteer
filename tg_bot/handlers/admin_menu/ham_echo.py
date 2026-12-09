import logging

from aiogram import types, Router
from aiogram.fsm.context import FSMContext

from database.models import User
from database.storage import StorageProtocol
from tg_bot.filters.admin_filters import FCMisNoneFilter
from tg_bot.handlers.h_separation import build_groups_keyboard
from utils.log import log
from utils.menu_admin_utils import create_system_kb, delete_loue_level_menu

logger = logging.getLogger(__name__)
router = Router(name="echo")


@router.message(FCMisNoneFilter())
async def echo_message_handler(message: types.Message, storage: StorageProtocol, user: User):
    """Если пользователь просто что-то прислал — возвращаем его к выбору групп."""
    keyboard = await build_groups_keyboard(user, storage)
    await message.answer(
        "📂 <b>Доступные группы кнопок:</b>\n<i>Выберите категорию из списка ниже</i>",
        reply_markup=keyboard,
        parse_mode="HTML"
    )


@router.callback_query()
async def echo_callback_handler(call: types.CallbackQuery, state: FSMContext, storage: StorageProtocol):
    """Сброс зависших состояний при нажатии на необработанную кнопку."""
    chat_id = call.message.chat.id
    chat_cfg = await storage.get_adm_chat(chat_id)

    await state.clear()

    if chat_cfg:
        await create_system_kb(chat=chat_cfg, mode='back', text="⚠️ Действие отменено (ошибка данных)")
        await storage.save_adm_chat(chat_cfg)
        await delete_loue_level_menu(chat=chat_cfg, type_menu='id_msg_lvl2')

    await call.message.answer("🔄 Что-то пошло не так. Состояние сброшено.")

    error_info = f"Необработанный Callback: '{call.data}'"
    await log.write(f"Admin: {error_info} | User: {call.from_user.username} (ID: {call.from_user.id})")

    await call.answer()


@router.message()
async def echo_error_message_handler(message: types.Message, state: FSMContext, storage: StorageProtocol):
    """Ловушка для любого текста, который пришел 'не вовремя'."""
    chat_id = message.chat.id
    chat_cfg = await storage.get_adm_chat(chat_id)

    await state.clear()

    if chat_cfg:
        await create_system_kb(chat=chat_cfg, mode='back', text="❌ Ошибка ввода: действие отменено")
        await storage.save_adm_chat(chat_cfg)

    await message.answer("⚠️ Некорректный ввод. Возвращаюсь в меню.")

    log_info = f"Ошибка ввода: '{message.text}'"
    await log.write(f"Admin: {log_info} | User: {message.from_user.username}", user='admin')




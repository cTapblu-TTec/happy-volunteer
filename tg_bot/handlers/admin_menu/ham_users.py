import logging

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.storage import StorageProtocol
from tg_bot.filters.base_filters import CallFilter
from tg_bot.handlers.admin_commands.ah_statistic import _send_stat_report
from utils.log import log
from utils.menu_admin_utils import create_system_kb, create_level_menu

logger = logging.getLogger(__name__)
router = Router(name="adm_users")


def get_users_main_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    buttons = [
        ('👥 Список пользователей', 'all_users'),
        ('➕ Добавить пользователя', 'add_user_start'),
        ('❌ Удалить пользователя', 'list_del_user'),
        ('♻️ Сброс статистики', 'clear_statistic')
    ]
    for text, callback in buttons:
        builder.row(InlineKeyboardButton(text=text, callback_data=callback))
    return builder.as_markup()


@router.callback_query(F.data == 'all_users')
async def users_list_view(call: CallbackQuery, storage: StorageProtocol):
    chat_cfg = await storage.get_adm_chat(call.message.chat.id)
    all_users = await storage.get_all_users(include_deleted=False)

    if not all_users:
        text = "<b>Список пользователей пуст.</b>"
    else:
        text = "👥 <b>Список активных пользователей:</b>\n\n"
        for i, user in enumerate(all_users, 1):
            id_label = user.tg_id or f"VK:{user.vk_id}"
            text += f"{i}. {user.name} (<code>{id_label}</code>)\n"

    await create_level_menu(
        chat=chat_cfg,
        type_menu='id_msg_lvl4',
        text=text
    )
    await storage.save_adm_chat(chat_cfg)
    await call.answer()


async def build_guests_kb(storage: StorageProtocol) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    guests = await storage.get_all_guests()
    for g in guests:
        id_label = g.tg_id or f"VK:{g.vk_id}"
        builder.row(InlineKeyboardButton(
            text=f"👤 Добавить {g.name or 'Без имени'} ({id_label})",
            callback_data=f"add_guest/{g.id}"
        ))
    return builder.as_markup()


@router.callback_query(F.data == 'Настройка пользователей')
async def users_main_menu(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    chat_cfg = await storage.get_adm_chat(call.message.chat.id)

    await create_system_kb(chat=chat_cfg, mode='back', text="🔙 Главное меню")
    await create_level_menu(
        chat=chat_cfg,
        type_menu='id_msg_lvl3',
        text="👥 <b>Управление доступом пользователей:</b>",
        keyboard=get_users_main_kb()
    )
    await storage.save_adm_chat(chat_cfg)
    await call.answer()


@router.callback_query(F.data == 'add_user_start')
async def users_select_guest(call: CallbackQuery, storage: StorageProtocol):
    chat_cfg = await storage.get_adm_chat(call.message.chat.id)
    guests = await storage.get_all_guests()

    if not guests:
        await create_level_menu(
            chat=chat_cfg,
            type_menu='id_msg_lvl4',
            text="⚠️ <b>Новых запросов на доступ нет.</b>\nСначала пользователь должен запустить бота.",
        )
        await create_system_kb(chat=chat_cfg, mode='back', text="🔙 Назад в меню")
        await storage.save_adm_chat(chat_cfg)
        return await call.answer("Список гостей пуст")

    keyboard = await build_guests_kb(storage)
    await create_level_menu(
        chat=chat_cfg,
        type_menu='id_msg_lvl4',
        text="📥 <b>Выберите гостя для предоставления доступа:</b>",
        keyboard=keyboard
    )
    await create_system_kb(chat=chat_cfg, mode='cancel', text="⌛ Ожидание выбора...")
    await storage.save_adm_chat(chat_cfg)
    await call.answer()


@router.callback_query(CallFilter(startswith='add_guest'))
async def users_confirm_add(call: CallbackQuery, storage: StorageProtocol):
    guest_id = int(call.data.split('/')[-1])
    chat_cfg = await storage.get_adm_chat(call.message.chat.id)

    new_user = await storage.approve_guest(guest_id)
    if new_user:
        text = f"✅ Пользователь <b>{new_user.name}</b> добавлен."
        await log.write(f"Admin: Добавлен пользователь {new_user.name}", user=call.from_user.username)
    else:
        text = "❌ Ошибка: гость не найден в списке."

    await create_level_menu(chat=chat_cfg, type_menu='id_msg_lvl4', text=text)
    await create_system_kb(chat=chat_cfg, mode='back', text="⚙️ Операция завершена")
    await storage.save_adm_chat(chat_cfg)
    await call.answer()


@router.callback_query(F.data == 'list_del_user')
async def users_list_to_delete(call: CallbackQuery, storage: StorageProtocol):
    builder = InlineKeyboardBuilder()
    all_users = await storage.get_all_users(include_deleted=False)
    for user in all_users:
        id_label = user.tg_id or f"VK:{user.vk_id}"
        builder.row(InlineKeyboardButton(
            text=f"🗑 Удалить {user.name} ({id_label})",
            callback_data=f"del_confirm/{user.id}"
        ))

    chat_cfg = await storage.get_adm_chat(call.message.chat.id)
    await create_level_menu(
        chat=chat_cfg,
        type_menu='id_msg_lvl4',
        text="⚠️ <b>Выберите пользователя для удаления доступа:</b>",
        keyboard=builder.as_markup()
    )
    await create_system_kb(chat=chat_cfg, mode='cancel', text="⌛ Ожидание выбора...")
    await storage.save_adm_chat(chat_cfg)
    await call.answer()


@router.callback_query(CallFilter(startswith='del_confirm'))
async def users_process_delete(call: CallbackQuery, storage: StorageProtocol):
    user_id = int(call.data.split('/')[-1])
    user = await storage.get_user(pk=user_id)
    chat_cfg = await storage.get_adm_chat(call.message.chat.id)

    if user and not user.deleted:
        await storage.delete_user(user)
        text = f"🚫 Пользователь удален: <b>{user.name}</b>"
        await log.write(f"Admin: Удален пользователь {user.name}", user=call.from_user.username)
    else:
        text = "❌ Пользователь уже удален или не найден."

    await create_level_menu(chat=chat_cfg, type_menu='id_msg_lvl4', text=text)
    await create_system_kb(chat=chat_cfg, mode='back', text="⚙️ Список обновлен")
    await storage.save_adm_chat(chat_cfg)
    await call.answer()


@router.callback_query(F.data == "clear_statistic")
async def users_clear_statistic(call: CallbackQuery, storage: StorageProtocol):
    chat_cfg = await storage.get_adm_chat(call.message.chat.id)

    report_success = await _send_stat_report(call.message, storage, only_statistical=False)

    if report_success:
        await storage.clear_day_stat()
        text = "✅ <b>Статистика сохранена в отчет и успешно сброшена.</b>"
        await log.write(f"♻️ Сброс статистики + отчет ({call.from_user.username})")
        await call.answer("Статистика очищена")
    else:
        text = "⚠️ <b>Сброс отменен!</b>\nНе удалось создать отчет. Проверьте логи сервера. Данные в безопасности."
        await call.answer("Ошибка! Сброс не выполнен", show_alert=True)

    await create_level_menu(chat=chat_cfg, type_menu='id_msg_lvl4', text=text)
    await create_system_kb(chat=chat_cfg, mode='back', text="🔙 Назад")
    await storage.save_adm_chat(chat_cfg)





import logging
import re

from aiogram import types, Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.models import User
from database.storage import StorageProtocol
from tg_bot.filters.base_filters import CallFilter
from utils.files_utils import get_button_clicks
from utils.log import log
from utils.medals_service import format_medals_showcase, format_leaderboard
from utils.menu_user_utils import create_user_menu, delete_old_user_menu, button_is_available
from utils.statistic_utils import get_sorted_stat

logger = logging.getLogger(__name__)


class FCM(StatesGroup):
    waite_my_new_name = State()
    waite_child_name = State()


router = Router(name="u_settings")


@router.message(F.text == 'Мои настройки')
async def show_settings_main(message: Message, storage: StorageProtocol, user: User):
    """Главное меню настроек."""
    text = "⚙️ <b>Ваши настройки:</b>"

    builder = InlineKeyboardBuilder()
    settings_map = [
        ('📊 Статистика за сегодня', 'user_stat_today'),
        ('📖 Описание кнопок', 'buttons_descr'),
        ('⌨️ Скрыть клавиатуру', 'hide_kb'),
        ('🏗 Режим выдачи блоков', 'toggle_multi_blocks'),
        ('🏷 Изменить имя в стат.', 'change_stat_name'),
        ('👶 Задать имя ребенка.', 'change_child_name'),
        ('💰 Мой баланс', 'my_balance'),
        ('💸 Сообщить о донате', 'start_donation'),
    ]

    for label, callback in settings_map:
        builder.row(InlineKeyboardButton(text=label, callback_data=callback))

    await create_user_menu(storage=storage, user_tg_id=user.tg_id, text=text, keyboard=builder.as_markup())


@router.callback_query(F.data == 'change_stat_name')
async def name_settings_menu(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    """Меню управления отображаемым именем."""
    current_name = user.name or "Не установлено"
    text = (
        f"🏷 Сейчас ваше имя: <b>{current_name}</b>\n\n"
        "Это имя отображается в общей статистике. "
        "Если у вас несколько аккаунтов, укажите одно имя, чтобы статистика объединилась."
    )

    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📝 Ввести новое", callback_data="input_name_start"))
    builder.row(InlineKeyboardButton(text="🗑 Сбросить", callback_data="reset_name"))

    await create_user_menu(storage=storage, user_tg_id=user.tg_id, text=text, keyboard=builder.as_markup())
    await call.answer()


@router.callback_query(F.data == 'input_name_start')
async def start_name_input(call: types.CallbackQuery, state: FSMContext, storage: StorageProtocol, user: User):
    """Переход в режим ожидания ввода имени."""
    text = "✍️ <b>Введите ваше новое имя:</b>\n<i>(До 15 символов, без спецсимволов)</i>"

    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="❌ Отмена", callback_data="Отмена"))

    await create_user_menu(storage=storage, user_tg_id=user.tg_id, text=text, keyboard=builder.as_markup())
    await state.set_state(FCM.waite_my_new_name)
    await call.answer()


@router.message(FCM.waite_my_new_name)
async def process_new_name(message: types.Message, state: FSMContext, storage: StorageProtocol, user: User):
    """Валидация и сохранение нового имени."""
    new_name = message.text.strip().lstrip('@')

    if not (2 <= len(new_name) <= 15) or not re.match(r'^[a-zA-Zа-яА-Я0-9_ ]+$', new_name):
        await message.answer("❌ <b>Недопустимое имя!</b>\nИспользуйте только буквы, цифры и пробелы (2-15 символов).")
        return

    old_name = user.name
    user.name = new_name
    await storage.save_user(user)

    await state.clear()
    await create_user_menu(storage=storage, user_tg_id=user.tg_id, text=f"✅ Имя успешно изменено на <b>{new_name}</b>")
    await log.write(f"Имя изменено: {old_name} -> {new_name}", user=user.tg_id)


@router.callback_query(F.data == 'reset_name')
async def reset_name(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    """Сброс имени в базе данных."""
    user.name = user.tg_user_name or f"user_{user.id}"
    await storage.save_user(user)

    await call.answer("🗑 Имя сброшено", show_alert=False)
    await log.write("Имя сброшено", user=user.tg_id)


@router.callback_query(F.data == 'toggle_multi_blocks')
async def toggle_blocks_mode(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    """Переключение режима 'Много блоков за раз'."""
    is_multi = user.use_many_blocks

    text = (
        "🏗 <b>Режим выдачи:</b>\n"
        "Включите, чтобы бот спрашивал количество блоков перед выдачей."
    )

    label = "🔴 Выключить" if is_multi else "🟢 Включить"
    callback_val = "0" if is_multi else "1"

    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text=label, callback_data=f"set_multi_mode/{callback_val}"))

    await create_user_menu(storage=storage, user_tg_id=user.tg_id, text=text, keyboard=builder.as_markup())
    await call.answer()

@router.callback_query(CallFilter(startswith='set_multi_mode'))
async def save_blocks_mode(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    """Запись настройки режима блоков."""
    mode = call.data.split('/')[-1] == "1"

    user.use_many_blocks = mode
    await storage.save_user(user)

    status = "включен" if mode else "выключен"
    await call.message.answer(f"✅ Режим 'Много блоков' {status}.")
    await delete_old_user_menu(storage, user.tg_id)
    await call.answer()


@router.callback_query(F.data == 'hide_kb')
async def process_hide_kb(call: types.CallbackQuery):
    """Удаление reply-клавиатуры."""
    await call.message.answer("⌨️ Клавиатура скрыта. Чтобы вернуть её, нажмите /start",
                              reply_markup=types.ReplyKeyboardRemove())
    await call.answer()


@router.callback_query(F.data == 'user_stat_today')
async def user_stat(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    statistic = await storage.get_user_day_stat(user.id)

    if not statistic:
        await call.message.answer('Вы сегодня ничего не брали')
        return await call.answer()

    _, list_buttons = await get_sorted_stat(storage, statistic)

    in_stat = []
    not_in_stat = []

    for st_butt in list_buttons:
        origin_btn = await storage.get_button(st_butt.name)
        is_statistical = origin_btn.statistical if origin_btn else False

        line = f"• {st_butt.name} — {st_butt.clicks}"

        if is_statistical:
            in_stat.append(line)
        else:
            not_in_stat.append(line)

    result_parts = []
    if in_stat:
        result_parts.append("📊 **В статистике:**\n" + "\n".join(in_stat))
    if not_in_stat:
        result_parts.append("📝 **Не в статистике:**\n" + "\n".join(not_in_stat))

    await call.message.answer("\n\n".join(result_parts) or "Данных нет", parse_mode="Markdown")
    await log.write('Личная статистика', user=user.name)
    await call.answer()


@router.callback_query(F.data == 'buttons_descr')
async def show_buttons_descriptions(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    """Показ описаний всех доступных кнопок и остатков."""
    output = ["📖 <b>Описание доступных кнопок:</b>\n"]
    is_admin = user.role == 'admin'

    all_buttons = await storage.get_buttons(only_active=False)
    for button in all_buttons:
        if await button_is_available(storage, button, user.name) or (is_admin and not button.hidden):
            clicks_left = await get_button_clicks(storage, button.name)
            remains = f" (Остаток: <code>{clicks_left}</code>)" if clicks_left else ""

            line = f"🔘 <b>{button.name}</b>{remains}\n└ {button.specification or 'Нет описания'}"
            output.append(line)

    full_text = "\n\n".join(output)
    if len(full_text) > 4096:
        full_text = full_text[:4000] + "\n... (список слишком велик)"

    await call.message.answer(full_text, parse_mode="HTML")
    await call.answer()


@router.callback_query(F.data == 'change_child_name')
async def child_name_settings_menu(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    """Меню управления отображаемым именем."""
    current_name = user.child_name or "Не установлено"
    text = (
        f"👶 Сейчас имя ребенка: <b>{current_name}</b>\n\n"
        "Это имя нужно для генерации ботом персонализированных сообщений. "
    )

    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📝 Ввести новое", callback_data="input_child_start"))
    builder.row(InlineKeyboardButton(text="🗑 Сбросить", callback_data="reset_child_name"))

    await create_user_menu(storage=storage, user_tg_id=user.tg_id, text=text, keyboard=builder.as_markup())
    await call.answer()


@router.callback_query(F.data == 'input_child_start')
async def input_child_start(call: types.CallbackQuery, state: FSMContext, storage: StorageProtocol, user: User):
    """Переход в режим ожидания ввода имени."""
    text = "✍️ <b>Введите новое имя ребенка:</b>\n<i>(До 15 символов, без спецсимволов)</i>"

    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="❌ Отмена", callback_data="Отмена"))

    await create_user_menu(storage=storage, user_tg_id=user.tg_id, text=text, keyboard=builder.as_markup())
    await state.set_state(FCM.waite_child_name)
    await call.answer()


@router.message(FCM.waite_child_name)
async def waite_child_name(message: types.Message, state: FSMContext, storage: StorageProtocol, user: User):
    """Валидация и сохранение нового имени."""
    new_name = message.text.strip().lstrip('@')

    if not (2 <= len(new_name) <= 15) or not re.match(r'^[a-zA-Zа-яА-Я ]+$', new_name):
        await message.answer("❌ <b>Недопустимое имя!</b>\nИспользуйте только буквы и пробелы (2-15 символов).")
        return

    old_name = user.child_name
    user.child_name = new_name
    await storage.save_user(user)

    await state.clear()
    await create_user_menu(storage=storage, user_tg_id=user.tg_id, text=f"✅ Имя ребенка успешно изменено на <b>{new_name}</b>")
    await log.write(f"Имя изменено: {old_name} -> {new_name}", user=user.tg_id)


@router.callback_query(F.data == 'reset_child_name')
async def reset_child_name(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    """Сброс имени ребенка в базе данных."""
    user.child_name = None
    await storage.save_user(user)

    await call.answer("🗑 Имя ребенка сброшено", show_alert=False)
    await log.write("Имя ребенка сброшено", user=user.tg_id)


@router.callback_query(F.data == 'user_medals')
async def show_user_medals(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    text = await format_medals_showcase(storage, user.id)
    await call.message.answer(text, parse_mode="HTML")
    await call.answer()


@router.callback_query(F.data == 'leaderboard')
async def show_leaderboard(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    text = await format_leaderboard(storage, user.id)
    await call.message.answer(text, parse_mode="HTML")
    await log.write("Просмотр Топ-10 волонтеров", user=user.name)
    await call.answer()
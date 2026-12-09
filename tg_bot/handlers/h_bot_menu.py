import logging

from aiogram import types, Router
from aiogram.filters import Command

from database.models import User, Moderator
from database.storage import StorageProtocol
from tg_bot.filters.base_filters import FilterForBattonsMenu, CallFilterForBattonsMenu
from utils.bot_utils import get_reply_kb
from utils.menu_admin_utils import delete_loue_level_menu

logger = logging.getLogger(__name__)
router = Router(name="menu")


async def get_group_button_list(group_name: str, user_name: str, is_admin: bool, storage: StorageProtocol) -> list[str]:
    """Формирует список имен доступных кнопок для конкретной группы."""
    button_list = []
    all_buttons = await storage.get_buttons(only_active=True)

    for button in all_buttons:
        if not button.group_buttons:
            continue
        button_group_names = [g.name for g in button.group_buttons]

        if group_name not in button_group_names:
            continue

        has_access = False
        if is_admin:
            has_access = True
        elif not button.hidden and not button.allowed_users:
            has_access = True
        elif button.allowed_users and user_name in button.allowed_users:
            has_access = True

        if has_access:
            button_list.append(button.name)

    return button_list or ['Выбор группы кнопок']


async def build_menu_keyboard(button_list: list[str], user_role: str, moder_data: Moderator | None):
    """Сборка Reply-клавиатуры с учетом ролей и прав модератора."""
    kb_rows = []

    if user_role == 'admin':
        kb_rows.append(['Мои настройки', 'Админка', 'Мониторинг'])
    elif user_role == 'moderator' and moder_data:
        row = ['Мои настройки']
        if moder_data.access_to_users_tools or moder_data.access_to_buttons_tools or moder_data.access_to_files_tools \
                or moder_data.access_to_groups_tools:
            row.append('Админка')
        if moder_data.access_to_state_tools:
            row.append('Мониторинг')
        if len(row) < 3:
            row.append('Выбор группы кнопок')
        kb_rows.append(row)
    else:
        kb_rows.append(['Мои настройки', 'Выбор группы кнопок'])

    for i in range(0, len(button_list), 2):
        kb_rows.append(button_list[i:i + 2])
    return get_reply_kb(kb_rows)


@router.message(FilterForBattonsMenu())
async def show_menu_from_msg(message: types.Message, storage: StorageProtocol, user: User):
    """Хендлер текстовых команд меню (названия групп или /команды)."""
    chat_id = message.chat.id
    is_admin = user.role == 'admin'
    is_moder = user.role == 'moderator'

    moder_data = await storage.get_moderator(user.id) if is_moder else None

    input_text = message.text
    if input_text.startswith('/'):
        gr_obj = await storage.get_group(en_name=input_text[1:])
        group_name = gr_obj.name if gr_obj else input_text
    else:
        group_name = input_text

    if group_name == 'Назад' and user.menu:
        group_name = user.menu

    btn_names = await get_group_button_list(group_name, user.name or "unknown", is_admin, storage)
    keyboard = await build_menu_keyboard(btn_names, user.role, moder_data)

    msg_text = f"📂 Группа: <b>{group_name}</b>"

    if is_admin or is_moder:
        chat_cfg = await storage.get_adm_chat(chat_id)
        if chat_cfg:
            await storage.update_adm_chat(chat_id, {'menu_back': False, 'menu_cancel': False})
            await delete_loue_level_menu(chat=chat_cfg, type_menu='id_msg_lvl1')

    await message.answer(msg_text, reply_markup=keyboard, parse_mode="HTML")

    user.menu = group_name
    await storage.save_user(user)


@router.callback_query(CallFilterForBattonsMenu())
async def show_menu_from_callback(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    """Хендлер выбора группы из инлайн-меню."""
    group_name = call.data.split('/')[-1]

    is_admin = user.role == 'admin'
    is_moder = user.role == 'moderator'
    moder_data = await storage.get_moderator(user.id) if is_moder else None

    btn_names = await get_group_button_list(group_name, user.name or "unknown", is_admin, storage)
    keyboard = await build_menu_keyboard(btn_names, user.role, moder_data)

    msg_text = f"📂 Группа: <b>{group_name}</b>"
    if is_admin or is_moder:
        msg_text += "\n<i>(Служебные кнопки добавлены автоматически)</i>"
        chat_cfg = await storage.get_adm_chat(call.message.chat.id)
        if chat_cfg:
            await storage.update_adm_chat(call.message.chat.id, {'menu_back': False, 'menu_cancel': False})
            await delete_loue_level_menu(chat=chat_cfg, type_menu='id_msg_lvl1')

    await call.message.answer(msg_text, reply_markup=keyboard, parse_mode="HTML")

    user.menu = group_name
    await storage.save_user(user)
    await call.answer()


@router.message(Command("del"))
async def remove_kb(message: types.Message):
    """Удаление Reply-клавиатуры."""
    await message.answer('Клавиатура убрана', reply_markup=types.ReplyKeyboardRemove())



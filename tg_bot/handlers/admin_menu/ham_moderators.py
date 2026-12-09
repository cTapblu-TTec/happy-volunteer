from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.storage import StorageProtocol
from utils.menu_admin_utils import create_level_menu, create_system_kb, edit_admin_message

router = Router(name="adm_moders")


class FCM(StatesGroup):
    wait_moder_id = State()


MODER_PERMS = {
    "access_to_buttons_tools": "Настройка кнопок",
    "access_to_users_tools": "Настройка пользователей",
    "access_to_groups_tools": "Настройка групп",
    "access_to_files_tools": "Настройка файлов",
    "access_to_state_tools": "Мониторинг"
}


async def moders_list_keyboard(storage: StorageProtocol):
    kb = InlineKeyboardBuilder()
    all_moders = await storage.get_all_moderators()

    for m in all_moders:
        u = await storage.get_user(pk=m.user_id)
        name_moder = (u.name if u else None) or f"ID:{m.user_id}"
        kb.row(InlineKeyboardButton(text=name_moder, callback_data=f"mod_open:{m.user_id}"))

    kb.row(InlineKeyboardButton(text="➕ Добавить модератора", callback_data="mod_add"))
    return kb.adjust(1).as_markup()


async def moder_perms_keyboard(user_id: int, storage: StorageProtocol):
    kb = InlineKeyboardBuilder()
    moder = await storage.get_moderator(user_id)

    if not moder:
        return None

    for attr, title in MODER_PERMS.items():
        val = getattr(moder, attr, False)
        status = "✅" if val else "❌"
        kb.row(InlineKeyboardButton(
            text=f"{status} {title}",
            callback_data=f"mod_tgl:{user_id}:{attr}")
        )

    kb.row(InlineKeyboardButton(text="🗑 Удалить доступ", callback_data=f"mod_del:{user_id}"))
    return kb.adjust(1).as_markup()


@router.callback_query(F.data == "Настройка модераторов")
async def moders_main_menu(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    adm_chat = await storage.get_adm_chat(call.message.chat.id)

    await create_system_kb(adm_chat, mode='back', text="Настройка модераторов")
    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl2',
        text="👥 Список модераторов ботa:",
        keyboard=await moders_list_keyboard(storage)
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("mod_open:"))
async def moder_edit_menu(call: CallbackQuery, storage: StorageProtocol):
    user_id = int(call.data.split(":")[1])
    adm_chat = await storage.get_adm_chat(call.message.chat.id)

    kb = await moder_perms_keyboard(user_id, storage)
    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl3',
        text=f"⚙️ Права доступа модератора <code>{user_id}</code>:",
        keyboard=kb
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("mod_tgl:"))
async def moder_toggle_perm(call: CallbackQuery, storage: StorageProtocol):
    _, moder_id, attr = call.data.split(":")
    moder_id = int(moder_id)

    moder = await storage.get_moderator(moder_id)
    if moder:
        current_val = getattr(moder, attr, False)
        new_val = not current_val

        await storage.update_moderator(moder_id, attr, new_val)

        adm_chat = await storage.get_adm_chat(call.message.chat.id)
        await edit_admin_message(
            chat=adm_chat,
            type_menu='id_msg_lvl3',
            text=f"⚙️ Права доступа модератора <code>{moder_id}</code>:",
            keyboard=await moder_perms_keyboard(moder_id, storage)
        )
        await call.answer("Статус изменен")


@router.callback_query(F.data == "mod_add")
async def moder_add_start(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    await state.set_state(FCM.wait_moder_id)

    await create_system_kb(adm_chat, mode='cancel', text="Ожидание данных...")
    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl3',
        text="Перешлите сообщение от будущего модератора или введите его ТГ @ник:"
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.message(FCM.wait_moder_id)
async def moder_add_finish(message: Message, state: FSMContext, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(message.chat.id)

    new_moder = None
    res_text = '❌ Неверный формат'

    if message.forward_from:
        tg_id = message.forward_from.id
        new_moder = await storage.get_user(tg_id=tg_id)
        if new_moder is None:
            res_text = '❌ Такого пользователя нет'

    elif message.text and (message.text[0] == '@'):
        target_username = message.text[1:]
        all_users = await storage.get_all_users(include_deleted=False)
        new_moder = next((u for u in all_users if u.tg_user_name == target_username), None)
        if new_moder is None:
            res_text = '❌ Неверный формат или такого пользователя нет'

    if new_moder:
        await storage.add_moderator(new_moder.id)
        res_text = f"✅ Модератор {new_moder.name} добавлен"

    await state.clear()
    await create_system_kb(adm_chat, mode='back', text=res_text)

    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl2',
        text="👥 Список модераторов ботa:",
        keyboard=await moders_list_keyboard(storage)
    )
    await storage.save_adm_chat(adm_chat)





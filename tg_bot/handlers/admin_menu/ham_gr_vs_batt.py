from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.storage import StorageProtocol
from utils.menu_admin_utils import create_level_menu, edit_admin_message

router = Router(name="btn_grp_link")


@router.callback_query(F.data == "Добавление кнопок в группы")
async def btn_links_lvl2(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    kb = InlineKeyboardBuilder()

    all_buttons = await storage.get_buttons(only_active=False)
    for btn in all_buttons:
        gr_names = ", ".join([g.name for g in btn.group_buttons])
        text = f"{btn.name} ({gr_names if gr_names else '—'})"
        kb.row(InlineKeyboardButton(text=text, callback_data=f"btn_link_open:{btn.id}"))

    adm_chat = await create_level_menu(
        chat=adm_chat, type_menu='id_msg_lvl2',
        text="🔗 Настройка связей (Кнопка -> Группы):",
        keyboard=kb.adjust(1).as_markup()
    )
    await storage.save_adm_chat(adm_chat)
    await call.answer()


@router.callback_query(F.data.startswith("btn_link_open:"))
async def btn_links_lvl3(call: CallbackQuery, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    btn_id = int(call.data.split(":")[1])

    btn = await storage.get_button_by_id(btn_id)
    linked_ids = [g.id for g in btn.group_buttons] if btn else []

    kb = InlineKeyboardBuilder()
    all_groups = await storage.get_all_groups()
    for grp in all_groups:
        mark = "✅" if grp.id in linked_ids else "❌"
        kb.row(InlineKeyboardButton(text=f"{mark} {grp.name}", callback_data=f"btn_grp_tgl:{btn_id}:{grp.id}"))

    adm_chat = await create_level_menu(
        chat=adm_chat, type_menu='id_msg_lvl3',
        text=f"Группы для кнопки: <b>{btn.name}</b>",
        keyboard=kb.adjust(1).as_markup()
    )
    await storage.save_adm_chat(adm_chat)
    await call.answer()


@router.callback_query(F.data.startswith("btn_grp_tgl:"))
async def btn_links_toggle(call: CallbackQuery, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    _, btn_id, grp_id = call.data.split(":")

    await storage.set_button_group(int(btn_id), int(grp_id))

    btn = await storage.get_button_by_id(int(btn_id))
    linked_ids = [g.id for g in btn.group_buttons] if btn else []

    kb = InlineKeyboardBuilder()
    all_groups = await storage.get_all_groups()
    for grp in all_groups:
        mark = "✅" if grp.id in linked_ids else "❌"
        kb.row(InlineKeyboardButton(text=f"{mark} {grp.name}", callback_data=f"btn_grp_tgl:{btn_id}:{grp.id}"))

    await edit_admin_message(adm_chat, 'id_msg_lvl3', f"Группы для кнопки: <b>{btn.name}</b>", kb.adjust(1).as_markup())
    await call.answer("Статус изменен")




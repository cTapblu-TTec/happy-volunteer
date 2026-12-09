import asyncio
from dataclasses import dataclass

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.models import Group
from database.storage import StorageProtocol
from utils.bot_utils import set_default_commands
from utils.menu_admin_utils import create_level_menu, create_system_kb, edit_admin_message

router = Router(name="adm_gr")


@dataclass()
class Data:
    group_tools = {
        'name': 'Имя группы',
        'hidden': 'Скрытая группа (1/0)',
        'users': 'Кому доступ скрытой',
        'specification': 'Описание',
    }


class FCM(StatesGroup):
    waite_group_text = State()
    waite_group_click = State()


async def groups_keyboard(storage: StorageProtocol):
    kb = InlineKeyboardBuilder()
    all_groups = await storage.get_all_groups()
    for grp in all_groups:
        kb.row(InlineKeyboardButton(text=f"{grp.name}", callback_data=f"gr_open:{grp.name}"))
    kb.row(InlineKeyboardButton(text="➕ Добавить группу", callback_data="gr_add"))
    return kb.adjust(1).as_markup()


async def tools_gr_keyboard(group_name: str, storage: StorageProtocol):
    kb = InlineKeyboardBuilder()
    group_data = await storage.get_group(name=group_name)

    if not group_data:
        return None

    for attr, title in Data.group_tools.items():
        val = getattr(group_data, attr, "—")
        if attr == 'hidden':
            val = "✅ Вкл" if val == 1 else "❌ Выкл"

        kb.row(InlineKeyboardButton(
            text=f"{title}: {val}",
            callback_data=f"gr_set:{group_name}:{attr}")
        )

    kb.row(InlineKeyboardButton(text="🗑 Удалить группу", callback_data=f"gr_del:{group_name}"))
    return kb.adjust(1).as_markup()


async def _process_save_and_refresh(gr_name: str, attr: str, val, storage: StorageProtocol) -> str:
    success = await storage.set_group_value(gr_name, attr, val)
    return "✅ Данные обновлены" if success else "❌ Ошибка БД"


@router.callback_query(F.data == "Настройка групп кнопок")
async def groups_menu(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    await create_system_kb(adm_chat, mode='back', text="Вы вошли в настройки")
    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl2',
        text="🔧 Настройка групп кнопок:",
        keyboard=await groups_keyboard(storage)
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("gr_open:"))
async def ham_open_group(call: CallbackQuery, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    gr_name = call.data.split(":")[1]

    kb = await tools_gr_keyboard(gr_name, storage)
    adm_chat = await create_level_menu(
        chat=adm_chat, type_menu='id_msg_lvl3',
        text=f"Параметры группы: <b>{gr_name}</b>",
        keyboard=kb
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("gr_set:"))
async def ham_ask_group_value(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    adm_chat = await storage.get_adm_chat(call.message.chat.id)

    _, gr_name, attr = call.data.split(":")
    await state.update_data(gr_name=gr_name, attr=attr)

    if attr == 'hidden':
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="✅ Включить", callback_data="gr_val_sel:1"))
        kb.row(InlineKeyboardButton(text="❌ Выключить", callback_data="gr_val_sel:0"))

        await state.set_state(FCM.waite_group_click)
        await create_system_kb(adm_chat, mode='cancel', text="Выберите значение:")
        adm_chat = await create_level_menu(
            chat=adm_chat, type_menu='id_msg_lvl4',
            text=f"🔘 Выберите <b>{Data.group_tools.get(attr, attr)}</b>:",
            keyboard=kb.adjust(1).as_markup()
        )
    else:
        await state.set_state(FCM.waite_group_text)
        await create_system_kb(adm_chat, mode='cancel', text="Ожидание ввода...")
        adm_chat = await create_level_menu(
            chat=adm_chat, type_menu='id_msg_lvl4',
            text=f"⌨️ Введите значение для <b>{Data.group_tools.get(attr, attr)}</b>:"
        )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.message(FCM.waite_group_text)
async def ham_save_group_value(message: Message, state: FSMContext, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(message.chat.id)

    data = await state.get_data()
    gr_name, attr = data.get("gr_name"), data.get("attr")

    val = message.text.strip()
    if val in ('None', '0', 'NONE', 'none', 'Нет', 'нет', 'НЕТ'):
        val = None

    res_text = await _process_save_and_refresh(gr_name, attr, val, storage)
    if attr == 'name':
        gr_name = val
        asyncio.create_task(edit_admin_message(
            adm_chat, type_menu='id_msg_lvl2',
            text="🔧 Настройка групп кнопок:", keyboard=await groups_keyboard(storage)
        ))

    if attr == 'specification':
        await set_default_commands(storage)

    await state.clear()
    await create_system_kb(adm_chat, mode='back', text=res_text)
    kb = await tools_gr_keyboard(gr_name, storage)
    adm_chat = await create_level_menu(
        chat=adm_chat, type_menu='id_msg_lvl3',
        text=f"Группа: {gr_name}",
        keyboard=kb
    )

    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("gr_val_sel:"), FCM.waite_group_click)
async def ham_group_value_selected(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(call.message.chat.id)

    data = await state.get_data()
    gr_name, attr = data.get("gr_name"), data.get("attr")
    val = call.data.split(":", 1)[1]

    if val in ['0', '1']:
        val = int(val)

    res_text = await _process_save_and_refresh(gr_name, attr, val, storage)

    await call.answer("Сохранено")
    await state.clear()
    await create_system_kb(adm_chat, mode='back', text=res_text)
    kb = await tools_gr_keyboard(gr_name, storage)
    adm_chat = await create_level_menu(adm_chat, 'id_msg_lvl3', f"Группа: {gr_name}", keyboard=kb)

    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data == "gr_add")
async def ham_add_group(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()

    new_gr = Group(name="Новая группа")
    await storage.save_group(new_gr)

    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    await call.answer("Группа создана")

    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl2',
        text="✅ Новая группа добавлена в список:",
        keyboard=await groups_keyboard(storage)
    )
    await storage.save_adm_chat(adm_chat)





import asyncio
import logging
from dataclasses import dataclass

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import InlineKeyboardButton, CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.models import Button
from database.storage import StorageProtocol
from utils.files_utils import get_button_clicks
from utils.menu_admin_utils import (
    create_level_menu, create_system_kb, edit_admin_message
)

logger = logging.getLogger(__name__)
router = Router(name="adm_butt")


@dataclass
class Data:
    button_tools = {
        'name': 'Имя кнопки',
        'work_file': 'Файл отметок',
        'size_blok': 'Кол-во отметок',
        'num_block': '№ блока',
        'name_block': 'Текст вначале',
        'shablon_file': 'Файл шаблона',
        'active': 'Вкл/Выкл',
        'sort': 'Порядок',
        'hidden': 'Скрытая',
        'specification': 'Описание',
        'allowed_users': 'Ограниченный доступ',
        'statistical': 'В статистике'
    }


class FCM(StatesGroup):
    waite_butt_value = State()
    waite_butt_file = State()


async def ham_buttons_keyboard(storage: StorageProtocol):
    kb = InlineKeyboardBuilder()
    all_btns = await storage.get_buttons(only_active=False)
    for btn in all_btns:
        clicks = await get_button_clicks(storage, btn.name)
        kb.row(InlineKeyboardButton(text=f"{btn.name} ({clicks or 0})", callback_data=f"btn_open:{btn.name}"))
    kb.row(InlineKeyboardButton(text="➕ Добавить кнопку", callback_data="ham_add"))
    return kb.adjust(1).as_markup()


async def ham_button_tools_keyboard(button_name: str, storage: StorageProtocol):
    kb = InlineKeyboardBuilder()
    btn_data = await storage.get_button(button_name)

    if not btn_data:
        return None

    for attr, title in Data.button_tools.items():
        val = getattr(btn_data, attr, "—")

        if attr in ['active', 'hidden', 'statistical']:
            val = "✅ Вкл" if val == 1 else "❌ Выкл"

        if attr in ['work_file', 'shablon_file', 'groups'] and val:
            val = val.name

        kb.row(InlineKeyboardButton(
            text=f"{title}: {val}",
            callback_data=f"ham_set:{button_name}:{attr}")
        )

    kb.row(InlineKeyboardButton(text="🗑 Удалить кнопку", callback_data=f"ham_del:{button_name}"))
    return kb.adjust(1).as_markup()


async def _process_save_and_refresh(btn_name: str, attr: str, val, storage: StorageProtocol) -> str:
    success = await storage.set_button_value(btn_name, attr, val)
    return "✅ Данные обновлены" if success else "❌ Ошибка БД"


@router.callback_query(F.data == "Настройка кнопок")
async def ham_buttons_menu(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    await create_system_kb(adm_chat, mode='back', text="Вы вошли в настройки")
    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl2',
        text="🔧 Настройка кнопок и параметров:",
        keyboard=await ham_buttons_keyboard(storage)
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("btn_open:"))
async def ham_open_button(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    btn_name = call.data.split(":")[1]
    kb = await ham_button_tools_keyboard(btn_name, storage)
    adm_chat = await create_level_menu(
        chat=adm_chat, type_menu='id_msg_lvl3',
        text=f"Параметры: <b>{btn_name}</b>",
        keyboard=kb
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)
@router.callback_query(F.data.startswith("ham_set:"))
async def ham_ask_value(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    _, btn_name, attr = call.data.split(":")
    await state.update_data(btn_name=btn_name, attr=attr)

    button_select_attrs = [
        'motive', 'group_buttons', 'work_file', 'shablon_file',
        'active', 'hidden', 'statistical'
    ]

    if attr in button_select_attrs:
        kb = InlineKeyboardBuilder()

        if attr in ['work_file', 'shablon_file']:
            all_files = await storage.get_all_files()
            for f_obj in all_files:
                kb.row(InlineKeyboardButton(text=f_obj.name, callback_data=f"ham_file_sel:{f_obj.name}"))
            kb.row(InlineKeyboardButton(text="❌ Выключить", callback_data="ham_file_sel:None"))

        elif attr in ['active', 'hidden', 'statistical']:
            kb.row(InlineKeyboardButton(text="✅ Включить", callback_data="ham_val_sel:1"))
            kb.row(InlineKeyboardButton(text="❌ Выключить", callback_data="ham_val_sel:0"))

        elif attr == 'group_buttons':
            all_groups = await storage.get_all_groups()
            for gr in all_groups:
                kb.row(InlineKeyboardButton(text=str(gr.name), callback_data=f"ham_val_gr:{gr.name}"))

        else:
            all_btns = await storage.get_buttons(only_active=False)
            options = set(getattr(b, attr, None) for b in all_btns if getattr(b, attr, None))
            for opt in options:
                kb.row(InlineKeyboardButton(text=str(opt), callback_data=f"ham_val_sel:{opt}"))

        await state.set_state(FCM.waite_butt_file)
        await create_system_kb(adm_chat, mode='cancel', text="Выберите значение:")
        adm_chat = await create_level_menu(
            chat=adm_chat, type_menu='id_msg_lvl4',
            text=f"🔘 Выберите <b>{Data.button_tools.get(attr, attr)}</b>:",
            keyboard=kb.adjust(1).as_markup()
        )
    else:
        await state.set_state(FCM.waite_butt_value)
        await create_system_kb(adm_chat, mode='cancel', text="Ожидание ввода...")
        adm_chat = await create_level_menu(
            chat=adm_chat, type_menu='id_msg_lvl4',
            text=f"⌨️ Введите значение для <b>{Data.button_tools.get(attr, attr)}</b>:"
        )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.message(FCM.waite_butt_value)
async def ham_save_value(message: Message, state: FSMContext, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(message.chat.id)

    data = await state.get_data()
    btn_name, attr = data.get("btn_name"), data.get("attr")
    val = message.text.strip()
    if val in ('None', '0', 'NONE', 'none', 'Нет', 'нет', 'НЕТ'):
        val = None

    if attr in ['num_block', 'size_blok', 'sort']:
        if val is None:
            val = '0'
        try:
            val = int(val)
        except ValueError:
            return await message.answer("❌ Введите число.")

    res_text = await _process_save_and_refresh(btn_name, attr, val, storage)

    if attr == 'name':
        btn_name = val
        asyncio.create_task(edit_admin_message(
            adm_chat, type_menu='id_msg_lvl2',
            text="🔧 Настройка кнопок и параметров:",
            keyboard=await ham_buttons_keyboard(storage)
        ))

    await state.clear()
    await create_system_kb(adm_chat, mode='back', text=res_text)
    kb = await ham_button_tools_keyboard(btn_name, storage)
    adm_chat = await create_level_menu(adm_chat, 'id_msg_lvl3', f"Кнопка: {btn_name}", keyboard=kb)

    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("ham_val_sel:"), FCM.waite_butt_file)
async def ham_value_selected(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(call.message.chat.id)

    data = await state.get_data()
    btn_name, attr = data.get("btn_name"), data.get("attr")
    val = call.data.split(":", 1)[1]

    if val in ['0', '1']:
        val = int(val)

    res_text = await _process_save_and_refresh(btn_name, attr, val, storage)

    await call.answer("Сохранено")
    await state.clear()
    await create_system_kb(adm_chat, mode='back', text=res_text)
    kb = await ham_button_tools_keyboard(btn_name, storage)
    adm_chat = await create_level_menu(adm_chat, 'id_msg_lvl3', f"Кнопка: {btn_name}", keyboard=kb)

    await storage.save_adm_chat(adm_chat)


@router.callback_query(FCM.waite_butt_file)
async def ham_file_selected(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(call.message.chat.id)

    data = await state.get_data()
    button_name = data.get("btn_name")
    attr_name = data.get("attr")

    if ":" not in call.data:
        await call.answer("Ошибка: некорректные данные", show_alert=True)
        return

    file_name = call.data.split(":", 1)[1]
    if file_name == "None":
        file_id = None
    else:
        file_obj = await storage.get_file(file_name)
        if not file_obj:
            await call.answer(f"Файл '{file_name}' не найден в системе", show_alert=True)
            return
        file_id = file_obj.id

    success = await storage.set_button_value(button_name, attr_name, file_id)

    if success:
        res_text = f"✅ Файл '{file_name}' привязан к кнопке"
        await call.answer("Данные сохранены")
    else:
        res_text = "❌ Ошибка записи в основную БД"
        await call.answer("Ошибка БД", show_alert=True)

    await state.clear()
    await create_system_kb(adm_chat, mode='back', text=res_text)
    kb = await ham_button_tools_keyboard(button_name, storage)
    adm_chat = await create_level_menu(
        adm_chat, 'id_msg_lvl3', f"Настройка кнопки: {button_name}", keyboard=kb)

    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data == "ham_add")
async def ham_add_button(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()

    new_button = Button(name="Новая кнопка", motive_id=1)
    await storage.save_button(new_button, immediate=True)

    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    await call.answer("Кнопка создана")

    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl2',
        text="✅ Новая кнопка добавлена в список:",
        keyboard=await ham_buttons_keyboard(storage)
    )
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("ham_del:"))
async def ham_delete_button(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    btn_name = call.data.split(":")[1]

    await storage.delete_button(btn_name)
    await call.answer(f"Кнопка '{btn_name}' удалена", show_alert=True)

    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl2',
        text="🔧 Настройка кнопок и параметров:",
        keyboard=await ham_buttons_keyboard(storage)
    )
    await storage.save_adm_chat(adm_chat)









import os

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.storage import StorageProtocol
from utils.files_utils import get_len_file, download_sended_file
from utils.log import log
from utils.menu_admin_utils import create_level_menu, create_system_kb

router = Router(name="adm_files")


class FileStates(StatesGroup):
    wait_line_number = State()
    wait_file_upload = State()


async def files_main_keyboard(storage: StorageProtocol):
    kb = InlineKeyboardBuilder()
    all_files = await storage.get_all_files()
    for file_obj in all_files:
        if file_obj.length is None:
            file_obj.length = await get_len_file(file_obj.name)
            await storage.save_file(file_obj)
        kb.row(InlineKeyboardButton(
            text=f"📄 {file_obj.name} ({file_obj.num_line} / {file_obj.length} строк)",
            callback_data=f"file_open:{file_obj.name}"
        ))

    kb.row(InlineKeyboardButton(text="➕ Добавить файл", callback_data="file_add"))
    kb.row(InlineKeyboardButton(text="ℹ️ Инструкция", callback_data="file_info"))
    return kb.adjust(1).as_markup()


def file_tools_keyboard(file_name: str, current_line: int):
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text=f"🔢 Текущая строка: {current_line}", callback_data=f"file_set_line:{file_name}"))
    kb.row(InlineKeyboardButton(text="🗑 Удалить файл", callback_data=f"file_del:{file_name}"))
    return kb.adjust(1).as_markup()


@router.callback_query(F.data == "Настройка файлов")
@router.callback_query(F.data == "file_main")
async def files_menu(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    await create_system_kb(adm_chat, mode='back', text="Управление файлами загрузки")

    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl2',
        text="📁 Список доступных файлов:",
        keyboard=await files_main_keyboard(storage)
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("file_open:"))
async def file_card_menu(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.clear()
    file_name = call.data.split(":")[1]
    file_obj = await storage.get_file(file_name)

    if not file_obj:
        return await call.answer("Файл не найден", show_alert=True)

    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl3',
        text=f"Настройки файла: <b>{file_obj.name}</b>\nВсего строк: {file_obj.length}",
        keyboard=file_tools_keyboard(file_name, file_obj.num_line)
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("file_set_line:"))
async def ask_file_line(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    file_name = call.data.split(":")[1]

    await state.update_data(edit_file_name=file_name)
    await state.set_state(FileStates.wait_line_number)

    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    await create_system_kb(adm_chat, mode='cancel', text="Ожидание ввода номера строки...")

    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl4',
        text="🔢 <b>Введите номер текущей строки:</b>\n(целое число)",
        keyboard=None
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.message(FileStates.wait_line_number)
async def save_file_line(message: Message, state: FSMContext, storage: StorageProtocol):
    val = message.text.strip()
    if not val.isdigit():
        return await message.answer("Пожалуйста, введите число.")

    data = await state.get_data()
    file_name = data.get("edit_file_name")
    new_line = int(val)

    file_obj = await storage.get_file(file_name)
    if file_obj:
        file_obj.num_line = new_line
        await storage.save_file(file_obj)
        res_text = f"✅ Строка {new_line} сохранена."
    else:
        res_text = "❌ Ошибка: файл потерян."

    adm_chat = await storage.get_adm_chat(message.chat.id)
    await state.clear()
    await create_system_kb(adm_chat, mode='back', text=res_text)

    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl3',
        text=f"Файл: <b>{file_name}</b>",
        keyboard=file_tools_keyboard(file_name, new_line)
    )
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data == "file_info")
async def file_instruction(call: CallbackQuery, storage: StorageProtocol):
    adm_chat = await storage.get_adm_chat(call.message.chat.id)

    t = ("Вы можете отправить боту файлы для работы с ними:\n "
         "1) При обычной отправке бот заменит старый файл с таким же именем и вернет вам его с "
         "информацией сколько строк отработано.\n"
         "2) В меню файлов есть режим 'Добавить файл', после нажатия этой кнопки боту можно отправить файл,"
         " которого раньше небыло.\n"
         "          ВНИМАНИЕ:\n"
         "- Если после загрузки файла бот стал неправильно работать, отправьте обратно боту старый файл, "
         "разберитесь что не так с вашим файлом и снова попробуйте его загрузить.\n"
         "- Если в файле есть русские символы, убедитесь что его кодировка - UTF8\n"
         "- Это опасная функция которой можно сломать бота, пользуйтесь осторожно, следите за тем, что вы загружаете.\n"
         "3) В меню файла можно изменить 'Текущую строку', чтобы бот начал выдачу с нужного места."
         )
    adm_chat = await create_level_menu(adm_chat, 'id_msg_lvl3', t, None)
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data.startswith("file_del:"))
async def delete_file_handler(call: CallbackQuery, storage: StorageProtocol):
    file_name = call.data.split(":")[1]
    file_obj = await storage.get_file(file_name)

    if not file_obj:
        return await call.answer("❌ Файл уже удален или не найден в системе.", show_alert=True)

    file_path = os.path.join('dir_files', file_name)

    try:
        await storage.delete_file(file_name)

        if os.path.exists(file_path):
            os.remove(file_path)
            status_disk = "Файл удален с диска."
        else:
            status_disk = "Файл не найден на диске, запись в БД стерта."

        await log.write(
            f"Admin: Полное удаление файла {file_name}",
            user=call.from_user.username or f"ID:{call.from_user.id}"
        )

        await call.answer(f"✅ Файл {file_name} успешно удален", show_alert=True)

    except Exception as e:
        await log.write(f"Ошибка при удалении файла {file_name}: {e}")
        return await call.answer("⚠️ Произошла ошибка при удалении.", show_alert=True)

    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    await create_system_kb(adm_chat, mode='back', text=f"Файл {file_name} удален. {status_disk}")

    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl2',
        text="📁 Список доступных файлов:",
        keyboard=await files_main_keyboard(storage)
    )

    await storage.save_adm_chat(adm_chat)


@router.callback_query(F.data == "file_add")
async def start_add_file(call: CallbackQuery, state: FSMContext, storage: StorageProtocol):
    await state.set_state(FileStates.wait_file_upload)

    adm_chat = await storage.get_adm_chat(call.message.chat.id)
    await create_system_kb(adm_chat, mode='cancel', text="Режим загрузки файла")

    adm_chat = await create_level_menu(
        chat=adm_chat,
        type_menu='id_msg_lvl3',
        text="📥 <b>Отправьте документ (.txt)</b>\n\n"
             "Бот сохранит его, рассчитает количество строк и добавит в список управления.",
        keyboard=None
    )
    await call.answer()
    await storage.save_adm_chat(adm_chat)


@router.message(FileStates.wait_file_upload, F.document)
async def process_new_file_upload(message: Message, state: FSMContext, storage: StorageProtocol):
    doc = message.document

    if not doc.file_name.endswith('.txt'):
        return await message.answer("⚠️ Ошибка: принимаются только файлы <b>.txt</b>")

    reply_text, is_ok = await download_sended_file(
        tg_file_id=doc.file_id,
        file_name=doc.file_name,
        storage=storage
    )

    adm_chat = await storage.get_adm_chat(message.chat.id)

    if is_ok:
        await state.clear()
        await create_system_kb(adm_chat, mode='back', text=f"✅ Файл {doc.file_name} добавлен!")

        adm_chat = await create_level_menu(
            chat=adm_chat,
            type_menu='id_msg_lvl2',
            text="📁 Список файлов обновлен:",
            keyboard=await files_main_keyboard(storage)
        )

        await log.write(
            f"Admin: Добавлен новый файл {doc.file_name}",
            user=message.from_user.username or f"ID:{message.from_user.id}"
        )
    else:
        await message.answer(f"❌ <b>Ошибка:</b>\n{reply_text}")

    await storage.save_adm_chat(adm_chat)




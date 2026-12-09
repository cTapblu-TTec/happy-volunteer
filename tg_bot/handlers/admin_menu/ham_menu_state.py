import asyncio
import logging
import os

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, Message, CallbackQuery, FSInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.storage import StorageProtocol
from utils.files_utils import get_len_file, get_button_clicks
from utils.log import log
from utils.menu_user_utils import create_user_menu
from utils.statistic_utils import get_sorted_stat, get_html_file

logger = logging.getLogger(__name__)
router = Router(name="monitoring")


@router.message(F.text == 'Мониторинг')
async def show_monitoring_menu(message: Message, state: FSMContext, storage: StorageProtocol):
    """Главное меню мониторинга."""
    await state.clear()

    builder = InlineKeyboardBuilder()
    buttons_map = [
        ('📊 Статистика (важное)', 'statistic_today'),
        ('📈 Статистика (всё)', 'statistic_all_tooday'),
        ('👥 Пользователи', 'list_users'),
        ('🚪 Гости', 'list_guests'),
        ('📁 Файлы', 'list_files'),
        ('🧱 Кнопки - группы - № блоков', 'buttons_groups'),
        ('🖇 Кнопки и файлы', 'buttons_files')
    ]

    for text, callback in buttons_map:
        builder.row(InlineKeyboardButton(text=text, callback_data=callback))

    await create_user_menu(
        storage,
        user_tg_id=message.from_user.id,
        text="🖥 <b>Мониторинг состояния бота:</b>",
        keyboard=builder.as_markup()
    )


@router.callback_query(F.data == 'list_users')
async def show_all_users(call: CallbackQuery, storage: StorageProtocol):
    """Список всех активных пользователей."""
    all_users = await storage.get_all_users(include_deleted=False)
    user_names = sorted(
        [u.name or "Без имени" for u in all_users],
        key=lambda x: str(x).lower()
    )

    response = [f"👥 <b>Всего пользователей: {len(all_users)}</b>\n"]
    response.extend([f"• {name}" for name in user_names])

    full_text = "\n".join(response)
    if len(full_text) > 4096:
        full_text = full_text[:4000] + "\n... (список обрезан)"

    await call.message.answer(full_text, parse_mode="HTML")
    await call.answer()
    await log.write("Запрошен список пользователей", user='admin')


@router.callback_query(F.data.startswith('statistic_'))
async def send_daily_statistic(call: CallbackQuery, storage: StorageProtocol):
    """Генерация и отправка HTML-отчета со статистикой."""
    only_stat = "all" not in call.data
    stat_records = await storage.get_day_stat(only_statistical=only_stat)

    if not stat_records:
        await call.message.answer("📭 Статистики по выбранным критериям за сегодня нет.")
        await call.answer()
        return

    list_users, list_buttons = await get_sorted_stat(storage, stat_records)
    file_path = f"stat{only_stat and '_' or '_all_'}{call.from_user.id}.html"
    await get_html_file(list_users, list_buttons, file_stat=file_path)

    try:
        await call.message.answer_document(
            FSInputFile(file_path),
            caption=f"📊 Статистика {only_stat and 'важное' or 'всё'}"
        )
    except Exception as e:
        logger.error(f"Ошибка отправки статистики: {e}")
        await call.message.answer("❌ Ошибка при отправке файла.")
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)

    await call.answer()
    await log.write(f"Сформирован отчет: {call.data}", user='admin')


@router.callback_query(F.data == 'list_files')
async def show_files_status(call: CallbackQuery, storage: StorageProtocol):
    """Состояние файлов: текущая строка и общая длина."""
    response = ["📁 <b>Состояние файлов в базе:</b>\n"]
    all_files = await storage.get_all_files()

    for file in all_files:
        if not file.length:
            file.length = await get_len_file(file.name)
            await storage.save_file(file)

        line = f"• <code>{file.name}</code>: {file.num_line} / {file.length}"
        response.append(line)

    await call.message.answer("\n".join(response), parse_mode="HTML")
    await call.answer()


@router.callback_query(F.data == 'list_guests')
async def show_guests_list(call: CallbackQuery, storage: StorageProtocol):
    """Список заблокированных или ожидающих гостей."""
    guests = await storage.get_all_guests()
    if not guests:
        await call.message.answer("🚪 Гостей сегодня не было.")
        await call.answer()
        return

    response = ["🚪 <b>Список гостей:</b>\n"]
    for g in guests:
        name_info = f"@{g.tg_user_name}" if g.tg_user_name else f"{g.tg_first_name or ''} {g.tg_last_name or ''}"
        response.append(f"• {name_info} (<code>{g.tg_id or f'VK:{g.vk_id}'}</code>)")

    await call.message.answer("\n".join(response), parse_mode="HTML")
    await call.answer()


@router.callback_query(F.data == 'buttons_groups')
async def buttons_groups_status(call: CallbackQuery, storage: StorageProtocol):
    stat_list, not_stat_list, hidden_list = [], [], []
    all_buttons = await storage.get_buttons(only_active=False)

    for btn in all_buttons:
        if isinstance(btn.group_buttons, list):
            groups_names = [g.name if hasattr(g, 'name') else str(g) for g in btn.group_buttons]
            groups_str = ", ".join(groups_names)
        elif isinstance(btn.group_buttons, str):
            groups_str = btn.group_buttons
        else:
            groups_str = "нет групп"

        num_info = f" - {btn.num_block}" if btn.num_block else ""
        btn_line = f"• {btn.name} [{groups_str}]{num_info}"

        if btn.hidden:
            hidden_list.append(btn_line)
        elif btn.statistical:
            stat_list.append(btn_line)
        else:
            not_stat_list.append(btn_line)

    sections = ["📌 **Кнопка [группы] № блока**"]
    mapping = [
        ("✅ В статистике", stat_list),
        ("⚪ Не в статистике", not_stat_list),
        ("🚫 Скрытые", hidden_list)
    ]

    for title, lines in mapping:
        if lines:
            lines.sort()
            sections.append(f"\n**{title}:**\n" + "\n".join(lines))

    await call.message.answer("\n".join(sections), parse_mode="Markdown")
    await log.write(f'admin_menu: Список кнопок ({call.from_user.username})')
    await call.answer()


@router.callback_query(F.data == 'buttons_files')
async def buttons_files(call: CallbackQuery, storage: StorageProtocol):
    button_list = await storage.get_buttons(only_active=False)
    tasks = [get_button_clicks(storage, btn.name) for btn in button_list]
    clicks_results = await asyncio.gather(*tasks)

    lines = []
    for btn, clicks in zip(button_list, clicks_results):
        if clicks:
            file_obj = btn.work_file
            file_name = file_obj.name if hasattr(file_obj, 'name') else str(file_obj)
            lines.append(f"• {btn.name} — {file_name} — {clicks}")

    if lines:
        header = "📊 **Кнопка — файл — осталось нажатий**\n\n"
        text = header + "\n".join(lines)
    else:
        text = "Ни у одной кнопки нет активных лимитов нажатий."

    await call.message.answer(text, parse_mode="Markdown")
    await log.write(f'admin_menu: Кнопки - файлы ({call.from_user.username})')
    await call.answer()





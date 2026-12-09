import asyncio
import logging
import os
from contextlib import suppress

import psutil
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile

from database.storage import StorageProtocol
from tg_bot.filters.base_filters import FilterRole
from utils.bot_utils import notify_admins
from utils.log import log

logger = logging.getLogger(__name__)
router = Router(name="adm_commands")
router.message.filter(FilterRole(role='admin'))


@router.message(Command("admin"))
async def show_admin_help(message: Message):
    """Список всех доступных текстовых команд для админа."""
    help_text = (
        "🛠 <b>Команды администратора:</b>\n\n"
        "<code>/set [file] [attr] [val]</code> — правка параметров файлов\n"
        "<code>/read_bd</code> — принудительно обновить кэш из БД\n"
        "<code>/adUser @username</code> — добавить из списка гостей\n"
        "<code>/dlUser @username</code> — мягкое удаление доступа\n"
        "<code>/sys</code> — мониторинг ресурсов сервера\n"
        "<code>/send_log</code> — получить файл лога\n"
        "<code>/clear_log</code> — очистить лог-файл\n"
        "<code>/exit</code> — экстренное выключение бота"
    )
    await message.answer(help_text, parse_mode="HTML")


@router.message(Command("set"))
async def admin_set_param(message: Message, storage: StorageProtocol):
    """Тонкая настройка параметров файлов в реальном времени."""
    args = message.text.split()
    if len(args) < 4:
        all_files = await storage.get_all_files()
        available_files = ", ".join(f.name for f in all_files)
        await message.answer(
            f"⚠️ <b>Ошибка!</b> Пример:\n<code>/set links.txt num_line 100</code>\n\n"
            f"<b>Доступно:</b>\n{available_files}",
            parse_mode="HTML"
        )
        return

    _, file_name, attr, value = args[:4]
    file_obj = await storage.get_file(file_name)

    if file_obj and attr == 'num_line' and value.isdigit():
        new_val = int(value)
        setattr(file_obj, attr, new_val)
        await storage.save_file(file_obj)

        await message.answer(f"✅ Для <code>{file_name}</code> установлено <code>{attr}={new_val}</code>",
                             parse_mode="HTML")
        await log.write(f"Admin SET: {file_name} {attr}={new_val}", user=message.from_user.username)
    else:
        await message.answer("❌ Неверные параметры или имя файла.")


@router.message(Command("sys"))
async def admin_sys_monitor(message: Message):
    """Отчет о загрузке системы."""
    report = ["🖥 <b>Системные ресурсы:</b>\n"]

    for part in psutil.disk_partitions():
        if 'loop' in part.device or 'snap' in part.device:
            continue
        with suppress(Exception):
            usage = psutil.disk_usage(part.mountpoint)
            report.append(
                f"💾 <b>Диск {part.mountpoint}:</b>\n"
                f"└ Использовано {usage.used // 10 ** 9}ГБ из {usage.total // 10 ** 9}ГБ ({usage.percent}%)"
            )

    mem = psutil.virtual_memory()
    report.append(
        f"\n🧠 <b>Оперативная память:</b>\n"
        f"└ Занято {mem.used // 10 ** 6}МБ / {mem.total // 10 ** 6}МБ ({mem.percent}%)"
    )

    await message.answer("\n".join(report), parse_mode="HTML")


@router.message(Command("adUser"))
async def admin_add_user_cmd(message: Message, storage: StorageProtocol):
    """Быстрое добавление пользователя по @username."""
    username = message.text.replace("/adUser", "").strip().lstrip('@')

    if not username:
        await message.answer("⚠️ Укажите ник: <code>/adUser username</code>", parse_mode="HTML")
        return

    all_guests = await storage.get_all_guests()
    guest = next((g for g in all_guests if g.tg_user_name == username), None)

    if guest:
        new_user = await storage.approve_guest(guest.id)
        if new_user:
            await message.answer(f"✅ Пользователь <b>{new_user.name}</b> добавлен.")
            await log.write(f"Admin: добавлен {username}", user=message.from_user.username)
            return

    await message.answer(f"❌ Гость @{username} не найден в базе.")


@router.message(Command("read_bd"))
async def adm_read_bd(message: Message, storage: StorageProtocol):
    try:
        await storage.reload_cache()

        all_users = await storage.get_all_users(include_deleted=False)
        tg_cnt = sum(1 for u in all_users if u.tg_id is not None)
        vk_cnt = sum(1 for u in all_users if u.vk_id is not None)
        all_btns = await storage.get_buttons(only_active=False)
        all_files = await storage.get_all_files()
        moders_cnt = len(storage.get_moderator_tg_ids())

        stats = (
            f"✅ <b>Данные успешно синхронизированы</b>\n\n"
            f"👥 Пользователей: {len(all_users)} (TG: {tg_cnt}, VK: {vk_cnt})\n"
            f"🔘 Кнопок: {len(all_btns)}\n"
            f"📁 Файлов: {len(all_files)}\n"
            f"🛡 Модераторов: {moders_cnt}"
        )

        await message.answer(stats, parse_mode="HTML")
        await log.write(f"Admin: Полная синхронизация БД ({message.from_user.username})")

    except Exception as e:
        await message.answer(f"❌ <b>Ошибка синхронизации:</b>\n<code>{e}</code>")
        await log.write(f"Error: Сбой синхронизации БД ({e})", user='system')


@router.message(Command("send_log"))
async def admin_get_logfile(message: Message):
    """Отправка файла лога админу."""
    path = 'log_system.txt'
    if os.path.exists(path):
        try:
            await message.reply_document(FSInputFile(path), caption="📄 Системный лог")
        except Exception as e:
            await message.answer(f"❌ Ошибка отправки: {e}")
    else:
        await message.answer("📭 Файл лога пуст или не найден.")


@router.message(Command("clear_log"))
async def adm_clear_log(message: Message):
    log_file = 'log_system.txt'

    if not os.path.exists(log_file):
        return await message.answer('❌ Файл лога еще не создан.')

    try:
        with open(log_file, 'w', encoding='utf-8') as f:
            f.truncate(0)

        await message.answer('✅ Системный лог успешно очищен.')
        await log.write("Admin: Лог очищен", user=message.from_user.username)

    except Exception as e:
        await message.answer(f'❌ Ошибка при очистке: {e}')


@router.message(Command("exit"))
async def admin_shutdown(message: Message):
    """Корректное завершение работы бота."""
    await log.write("⚠️ ПОЛУЧЕНА КОМАНДА НА ВЫКЛЮЧЕНИЕ", user=message.from_user.username)
    await log.flush_all()

    await notify_admins(f"🔴 Бот выключен администратором @{message.from_user.username}")

    await asyncio.sleep(1)
    raise SystemExit(0)




import asyncio
import logging
import os
from contextlib import suppress

from aiogram.exceptions import TelegramAPIError

from config.config import bot
from database.models import File, TgFileId
from database.storage import StorageProtocol
from utils.bot_utils import notify_admins

logger = logging.getLogger(__name__)
DIR_FILES = 'dir_files'


async def get_len_file(file_name: str) -> int:
    """Подсчет количества строк в файле без полной загрузки в память."""
    path = os.path.join(DIR_FILES, file_name)
    try:
        def count_lines():
            with open(path, "r", encoding='utf-8') as f:
                return sum(1 for _ in f)

        return await asyncio.to_thread(count_lines)
    except FileNotFoundError:
        await notify_admins(f'Файл {file_name} не найден в папке "{DIR_FILES}"')
        return 0
    except Exception as e:
        logger.error(f"Ошибка при подсчете строк в {file_name}: {e}")
        return 0


async def get_button_clicks(storage: StorageProtocol, button_name: str) -> int:
    """Расчет оставшегося количества кликов для кнопки."""
    button = await storage.get_button(button_name)
    if not button or not button.work_file:
        return 0

    file_obj = await storage.get_file(button.work_file.name)
    if not file_obj:
        return 0

    if not file_obj.length:
        file_obj.length = await get_len_file(file_obj.name)

    remaining_lines = file_obj.length - file_obj.num_line
    size_block = button.size_blok or 1

    return max(0, remaining_lines // size_block)


async def download_sended_file(tg_file_id: str, file_name: str, storage: StorageProtocol):
    """Загрузка файла из TG, обновление БД и очистка кэша."""
    path = os.path.join(DIR_FILES, file_name)
    old_path = f"{path}_old.txt"

    try:
        if os.path.exists(path):
            os.replace(path, old_path)

        if not await download_file_from_tg(tg_file_id, file_name):
            raise Exception("Ошибка скачивания из Telegram")

        length = await get_len_file(file_name)
        if length == 0:
            raise UnicodeError("Файл пуст или имеет неверную кодировку")

        new_tg_file = TgFileId(tg_file_id=tg_file_id, name=file_name)
        id_in_tg_id = await storage.add_tg_file_id(new_tg_file)

        existing = await storage.get_file(file_name)
        if existing:
            existing.length = length
            existing.num_line = 0
            existing.id_in_tg_id = id_in_tg_id
            updated_file = existing
        else:
            updated_file = File(
                name=file_name,
                length=length,
                num_line=0,
                id_in_tg_id=id_in_tg_id
            )

        await storage.save_file(updated_file, immediate=True)

        with suppress(FileNotFoundError):
            os.remove(old_path)

        return "Файл успешно обновлен", True

    except Exception as e:
        logger.error(f"Ошибка при обновлении файла {file_name}: {e}")
        if os.path.exists(old_path):
            os.replace(old_path, path)
        return f"Ошибка: {str(e)}", False


async def download_file_from_tg(file_tg_id: str, file_name: str) -> bool:
    """Техническое скачивание файла через API aiogram."""
    path = os.path.join(DIR_FILES, file_name)
    try:
        file = await bot.get_file(file_tg_id)
        await bot.download_file(file.file_path, path)
        return True
    except TelegramAPIError as e:
        logger.error(f"TelegramAPIError при скачивании {file_name}: {e}")
        await notify_admins(f"Ошибка скачивания {file_name} из TG")
        return False


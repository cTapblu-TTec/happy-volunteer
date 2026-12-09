import logging
import os

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile

from database.storage import StorageProtocol
from tg_bot.filters.base_filters import FilterRole
from utils.log import log
from utils.statistic_utils import get_sorted_stat, get_html_file

logger = logging.getLogger(__name__)
router = Router(name="adm_stat_commands")

router.message.filter(FilterRole(role='admin'))


async def _send_stat_report(message: Message, storage: StorageProtocol, only_statistical: bool) -> bool:
    """Генерирует и отправляет отчет. Возвращает True, если файл успешно отправлен."""
    stat_records = await storage.get_day_stat(only_statistical=only_statistical)

    if not stat_records:
        await message.answer("📭 Статистики за сегодня нет. Сбрасывать нечего.")
        return False

    file_path = f"stat_report_{message.from_user.id}.html"

    try:
        list_users, list_buttons = await get_sorted_stat(storage, stat_records)
        await get_html_file(list_users, list_buttons, file_stat=file_path)

        caption = "📊 Финальный отчет перед сбросом"
        await message.answer_document(
            document=FSInputFile(file_path),
            caption=caption
        )
        success = True
    except Exception as e:
        logger.error(f"Ошибка генерации отчета: {e}")
        await message.answer(f"❌ Ошибка при формировании файла: {e}")
        success = False
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)

    return success


@router.message(Command("clear_stat"))
async def cmd_clear_stat(message: Message, storage: StorageProtocol):
    """Команда /clear_stat — отправка отчета и полная очистка."""
    await message.answer("🔄 Формирую финальный отчет перед сбросом...")

    if await _send_stat_report(message, storage, only_statistical=False):
        await log.write(
            f"⚠️ ВНИМАНИЕ: Статистика сброшена админом {message.from_user.username}",
            user=message.from_user.username
        )
        await storage.clear_day_stat()
        await message.answer("♻️ <b>Статистика за сегодня полностью очищена.</b>", parse_mode="HTML")
    else:
        await message.answer("⚠️ <b>Сброс отменен:</b> отчет не был отправлен (статистика пуста или произошла ошибка).", parse_mode="HTML")


@router.message(Command("stat"))
async def cmd_stat_short(message: Message, storage: StorageProtocol):
    """Команда /stat — только важные события."""
    await _send_stat_report(message, storage, only_statistical=True)


@router.message(Command("all_stat"))
async def cmd_stat_all(message: Message, storage: StorageProtocol):
    """Команда /all_stat — все клики."""
    await _send_stat_report(message, storage, only_statistical=False)




import asyncio
import logging
import os
import socket

import aiohttp
from aiogram.types import FSInputFile
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from pytz import timezone

from config import config
from config.config import bot, settings
from database.storage import StorageProtocol
from services.vk_watcher import sync_vk_likes_job
from utils.bot_utils import safe_tg_send
from utils.medals_service import award_daily_medals, award_weekly_medals
from utils.statistic_utils import get_html_file, get_sorted_stat

logger = logging.getLogger(__name__)


async def list_all_users(storage: StorageProtocol) -> str:
    raw_users = await storage.get_all_users(include_deleted=False)
    if not raw_users:
        return "Пользователей пока нет."

    list_users = []
    for u in raw_users:
        name = u.name or u.tg_user_name or "Unknown"
        platforms = []
        if u.tg_id:
            platforms.append(f"TG: {u.tg_id}")
        if u.vk_id:
            platforms.append(f"VK: {u.vk_id}")
        platform_str = " / ".join(platforms) if platforms else "без ID"
        list_users.append(f"{name} ({platform_str})")

    list_users.sort(key=lambda x: x.lower())

    num = len(list_users)
    users_str = "\n".join(list_users)
    return f"Всего {num} пользователей:\n{users_str}"


def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 1))
        local_ip = s.getsockname()[0]
    except Exception:
        local_ip = '127.0.0.1'
    finally:
        s.close()
    return local_ip


async def get_public_ip():
    url = 'https://ipify.org'
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url, timeout=5) as response:
                if response.status == 200:
                    text = await response.text()
                    if "ip" in text:
                        import json
                        data = json.loads(text)
                        return data.get('ip')
                    return text.strip()
        except Exception as e:
            logger.error(f"Ошибка получения IP: {e}")
        return None


async def reset_statistics(storage: StorageProtocol) -> None:
    """Собирает и отправляет статистику, затем сбрасывает её."""
    stat_types = {'norm': 'обычная', 'all': 'вся'}

    async def process_stat(suffix: str, label: str):
        try:
            is_all_stat = (suffix == 'all')
            file_path = f'stat_{suffix}.html'

            # 1. Получаем данные
            stat_records = await storage.get_day_stat(only_statistical=is_all_stat)

            if not stat_records:
                logger.info(f"Статистика за {label} пуста, пропускаем.")
                return

            # 2. Генерируем данные и создаем файл
            list_users, list_buttons = await get_sorted_stat(storage, stat_records)
            await get_html_file(list_users, list_buttons, file_stat=file_path)

            # 3. ОТПРАВКА
            if os.path.exists(file_path):
                await safe_tg_send(bot.send_document(
                    chat_id=settings.ADMIN_LOG_CHAT,
                    document=FSInputFile(file_path),
                    caption=f'📊 Статистика: {label}'
                ))
            else:
                logger.error(f"Файл {file_path} не был найден на диске после генерации.")

        except Exception as e:
            logger.exception(f"Критическая ошибка при обработке {label} статистики")
            await safe_tg_send(bot.send_message(settings.ADMIN_LOG_CHAT, f"⚠️ Ошибка {label} статистики: {e}"))

    await asyncio.gather(*(process_stat(s, l) for s, l in stat_types.items()))

    await award_daily_medals(storage, vk_api=getattr(config, "vk_api", None))
    await storage.clear_day_stat()
    logger.info("Статистика успешно сброшена после отправки отчетов.")


async def reset_butt_block(storage: StorageProtocol) -> None:
    """Сбрасывает номера блоков для кнопок пакетом."""
    all_buttons = await storage.get_buttons(only_active=False)
    to_update = [b for b in all_buttons if b.num_block != 1]

    if to_update:
        for button in to_update:
            button.num_block = 1
        await storage.batch_save_buttons(to_update)

    await safe_tg_send(bot.send_message(settings.ADMIN_LOG_CHAT, 'Номера блоков для всех кнопок сброшены'))


async def reset(storage: StorageProtocol) -> None:
    """Общий процесс ежедневного сброса."""
    await reset_statistics(storage)
    await reset_butt_block(storage)
    logger.info("Ежедневный сброс успешно выполнен")


async def add_scheduler(storage: StorageProtocol):
    scheduler = AsyncIOScheduler(timezone=timezone('Europe/Moscow'))
    scheduler.add_job(reset, 'cron', args=(storage,), hour=2, minute=30, misfire_grace_time=3600)
    scheduler.add_job(
        award_weekly_medals,
        'cron',
        args=(storage,),
        kwargs={"vk_api": getattr(config, "vk_api", None)},
        day_of_week='mon',
        hour=3,
        minute=0,
        misfire_grace_time=3600
    )
    scheduler.add_job(
        sync_vk_likes_job,
        'interval',
        minutes=4,
        args=(storage, getattr(settings, "VK_SERVICE_TOKEN", None)),
        id="vk_likes_watcher",
        replace_existing=True,
    )
    scheduler.start()

import asyncio
import logging
from contextlib import suppress

from SQLAdmin.server import uvi
from config import config
from database.abstract_layer import create_db
from database.storage import create_storage
from general_work.get_text import cached_files
from utils.admin_utils import add_scheduler
from utils.at_start_bot import tuning_aiogram, run_tg_polling_safe, check_tg_available
from utils.log import log
from utils.medals_service import ensure_default_medals


async def main():
    config.logging_set_config()
    logger = logging.getLogger(__name__)

    # 1. Инициализация БД и единого хранилища данных (Storage)
    engine = config.async_engine()
    db = await create_db(engine)
    storage = await create_storage(db, file_cache_dict=cached_files)

    await ensure_default_medals(storage) # Медали планировщик
    # 2. Фоновые службы (Планировщик и Админка работают всегда)
    await add_scheduler(storage)
    tasks = [
        asyncio.create_task(uvi(engine, storage, config.settings.site), name="SQLAdmin")
    ]

    # 3. Инициализация и безопасный запуск Telegram
    if config.bot and await check_tg_available(config.bot):
        dp = await tuning_aiogram(config.bot, storage, config.settings.admins_list)
        tasks.append(
            asyncio.create_task(run_tg_polling_safe(config.bot, dp, storage), name="TelegramBot")
        )

    # 4. Инициализация и запуск VK
    if config.settings.VK_TOKEN:
        from vk_bot.runner import run_vk_polling_safe
        tasks.append(asyncio.create_task(run_vk_polling_safe(storage), name="VKBot"))

    logger.info("🚀 Система запущена.")

    try:
        # Работаем, пока активны фоновые задачи (даже если Telegram не запустился)
        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        pass
    finally:
        logger.info("💾 Сохранение данных перед выключением...")
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

        await log.flush_all()
        await storage.shutdown()
        if config.bot:
            await config.bot.session.close()
        await engine.dispose()
        logger.info("👋 Система успешно остановлена.")


if __name__ == "__main__":
    with suppress(KeyboardInterrupt, SystemExit):
        asyncio.run(main())

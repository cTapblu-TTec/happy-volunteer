import asyncio
import logging
from vkbottle import Bot as VKBot

from config import config
from database.storage import StorageProtocol
from vk_bot.middlewares import VkRoleMiddleware
from vk_bot.vk_handlers import bps

logger = logging.getLogger(__name__)


async def run_vk_polling_safe(storage: StorageProtocol):
    if not config.settings.VK_TOKEN:
        return

    try:
        VkRoleMiddleware.storage = storage

        vk_bot = VKBot(token=config.settings.VK_TOKEN)
        config.vk_api = vk_bot.api
        for bp in bps:
            bp.load(vk_bot)
        vk_bot.labeler.message_view.register_middleware(VkRoleMiddleware)
        vk_bot.labeler.raw_event_view.register_middleware(VkRoleMiddleware)

        logger.info("✅ VK-бот запущен и слушает Long Poll.")
        await vk_bot.run_polling()
    except asyncio.CancelledError:
        logger.info("🛑 Поллинг VK остановлен.")
    except Exception as e:
        logger.error(f"🔥 Критический сбой VK-бота: {e}", exc_info=True)
    finally:
        config.vk_api = None

import asyncio
import logging
from datetime import datetime

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from vkbottle import VKAPIError

from config import config
from database.storage import StorageProtocol
from utils.messenger import strip_html

logger = logging.getLogger("broadcaster")

broadcast_state = {
    "is_running": False,
    "started_at": None,
    "finished_at": None,
    "target": "all",
    "tg_ok": 0,
    "tg_err": 0,
    "vk_ok": 0,
    "vk_err": 0,
    "total_users": 0,
}


async def run_broadcast(storage: StorageProtocol, text: str, target: str = "all", skip_vk_if_tg: bool = False):
    """
    Фоновая массовая рассылка активным волонтерам.
    target: 'all' | 'tg' | 'vk'
    """
    if broadcast_state["is_running"]:
        return

    users = await storage.get_all_users(include_deleted=False)

    broadcast_state.update({
        "is_running": True,
        "started_at": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
        "finished_at": None,
        "target": target,
        "tg_ok": 0,
        "tg_err": 0,
        "vk_ok": 0,
        "vk_err": 0,
        "total_users": len(users),
    })

    vk_api = getattr(config, "vk_api", None)
    vk_text = strip_html(text)

    try:
        for user in users:
            sent_tg = False

            if target in ("all", "tg") and user.tg_id and config.bot:
                try:
                    await config.bot.send_message(chat_id=user.tg_id, text=text)
                    broadcast_state["tg_ok"] += 1
                    sent_tg = True
                    await asyncio.sleep(0.05)
                except TelegramRetryAfter as e:
                    await asyncio.sleep(e.retry_after)
                    try:
                        await config.bot.send_message(chat_id=user.tg_id, text=text)
                        broadcast_state["tg_ok"] += 1
                        sent_tg = True
                    except Exception:
                        broadcast_state["tg_err"] += 1
                except (TelegramForbiddenError, Exception) as e:
                    broadcast_state["tg_err"] += 1
                    logger.warning(f"TG рассылка не доставлена user_id={user.id} (tg={user.tg_id}): {e}")

            if target in ("all", "vk") and user.vk_id and vk_api:
                if skip_vk_if_tg and sent_tg:
                    continue
                try:
                    await vk_api.messages.send(
                        user_id=user.vk_id,
                        message=vk_text,
                        random_id=0,
                    )
                    broadcast_state["vk_ok"] += 1
                    await asyncio.sleep(0.35)
                except VKAPIError as e:
                    broadcast_state["vk_err"] += 1
                    logger.warning(f"VK рассылка не доставлена user_id={user.id} (vk={user.vk_id}): {e}")
                except Exception as e:
                    broadcast_state["vk_err"] += 1
                    logger.warning(f"VK ошибка рассылки user_id={user.id}: {e}")
    finally:
        broadcast_state["is_running"] = False
        broadcast_state["finished_at"] = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        logger.info(
            f"Рассылка завершена: TG={broadcast_state['tg_ok']}/{broadcast_state['tg_err']}, "
            f"VK={broadcast_state['vk_ok']}/{broadcast_state['vk_err']}"
        )


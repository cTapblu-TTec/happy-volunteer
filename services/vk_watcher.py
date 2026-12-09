import json
import logging
from typing import Optional

import aiohttp

from database.storage import StorageProtocol
from services.economy import EconomyService
from utils.messenger import send_to_user

logger = logging.getLogger("vk_watcher")
VK_API_URL = "https://vk.com"
VK_API_VERSION = "5.199"

# VKScript: получает последние N постов стены и лайки для каждого из них за 1 запрос
VKSCRIPT_SCAN_LIKES = """
var owner_id = Args.owner_id;
var count = parseInt(Args.count);
var posts = API.wall.get({"owner_id": owner_id, "count": count, "filter": "owner"}).items;
var result = [];
var i = 0;
while (i < posts.length) {
    var pid = posts[i].id;
    var likes = API.likes.getList({
        "type": "post",
        "owner_id": owner_id,
        "item_id": pid,
        "count": 100
    }).items;
    result.push({"post_id": pid, "user_ids": likes});
    i = i + 1;
}
return result;
"""

async def sync_vk_likes_job(
    storage: StorageProtocol,
    service_token: Optional[str],
    posts_limit: int = 10,
) -> int:
    """
    Фоновая задача для APScheduler: проверяет лайки на свежих постах всех активных фондов.
    Возвращает количество новых начислений.
    """
    if not service_token:
        logger.debug("VK_SERVICE_TOKEN не задан, фоновый сбор лайков пропущен.")
        return 0

    orgs = await storage.get_active_vk_organizations()
    if not orgs:
        return 0

    economy = EconomyService(storage)
    total_awarded = 0

    async with aiohttp.ClientSession() as http:
        for org in orgs:
            if not org.vk_group_id:
                continue
            try:
                posts_likes = await _fetch_group_likes_batch(
                    http, service_token, org.vk_group_id, min(posts_limit, 24)
                )
                for item in posts_likes:
                    post_id = item.get("post_id")
                    for vk_uid in item.get("user_ids") or []:
                        res = await economy.reward_social_action(
                            vk_user_id=int(vk_uid),
                            vk_group_id=int(org.vk_group_id),
                            vk_post_id=int(post_id),
                            action_type="like",
                        )
                        if res and res.awarded:
                            total_awarded += 1
                            user = await storage.get_user(vk_id=int(vk_uid))
                            if user:
                                await send_to_user(
                                    user,
                                    f"❤️ <b>+{res.coins_delta} монет</b> за лайк поста фонда!\n"
                                    f"Баланс: <b>{res.new_balance}</b> монет.",
                                )
            except Exception as e:
                logger.error(f"Ошибка vk_watcher для фонда {org.name} (vk={org.vk_group_id}): {e}")

    if total_awarded:
        logger.info(f"vk_watcher: начислено монет за {total_awarded} новых лайков.")
    return total_awarded

async def _fetch_group_likes_batch(
    http: aiohttp.ClientSession,
    service_token: str,
    vk_group_id: int,
    posts_count: int,
) -> list[dict]:
    data = {
        "code": VKSCRIPT_SCAN_LIKES,
        "owner_id": -abs(vk_group_id),
        "count": posts_count,
        "access_token": service_token,
        "v": VK_API_VERSION,
    }
    async with http.post(VK_API_URL, data=data, timeout=15) as resp:
        payload = await resp.json()

    if "error" in payload:
        raise RuntimeError(f"VK API error: {json.dumps(payload['error'], ensure_ascii=False)}")

    return payload.get("response") or []

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse

from database.storage import StorageProtocol
from services.economy import EconomyService
from utils.messenger import send_to_user

logger = logging.getLogger("vk_callback")
vk_callback_router = APIRouter(prefix="/api/v1/vk", tags=["vk"])

def get_storage(request: Request) -> StorageProtocol:
    return request.app.state.storage

def get_economy(request: Request) -> EconomyService:
    return request.app.state.economy

@vk_callback_router.post("/callback", response_class=PlainTextResponse)
async def vk_callback_handler(
    payload: Dict[str, Any],
    storage: StorageProtocol = Depends(get_storage),
    economy: EconomyService = Depends(get_economy),
):
    event_type = payload.get("type")
    group_id = payload.get("group_id")
    if not group_id:
        raise HTTPException(status_code=400, detail="Missing group_id")

    org = await storage.get_organization_by_vk_group(int(group_id))
    if not org:
        logger.warning(f"VK Callback от неизвестной/неактивной группы {group_id}")
        return "ok"

    # Проверка секретного ключа, если он задан в карточке фонда
    if org.vk_secret_key and payload.get("secret") != org.vk_secret_key:
        logger.warning(f"Неверный secret key от группы ВК {group_id}")
        raise HTTPException(status_code=403, detail="Invalid secret")

    # 1. Подтверждение адреса сервера в настройках сообщества ВК
    if event_type == "confirmation":
        return org.vk_confirmation_token or ""

    obj = payload.get("object") or {}

    # 2. Мгновенный учет репоста записи сообщества
    if event_type == "wall_repost":
        vk_user_id = obj.get("from_id")
        # В репосте оригинальный пост лежит в copy_history[0]
        copy_history = obj.get("copy_history") or []
        orig_post = copy_history[0] if copy_history else {}
        post_id = orig_post.get("id") or obj.get("id")

        if vk_user_id and vk_user_id > 0 and post_id:
            await _process_and_notify(
                storage, economy, int(vk_user_id), int(group_id), int(post_id), "repost", "репост"
            )

    # 3. Мгновенный учет нового комментария под постом
    elif event_type == "wall_reply_new":
        vk_user_id = obj.get("from_id")
        post_id = obj.get("post_id")
        if vk_user_id and vk_user_id > 0 and post_id:
            await _process_and_notify(
                storage, economy, int(vk_user_id), int(group_id), int(post_id), "comment", "комментарий"
            )

    return "ok"

async def _process_and_notify(
    storage: StorageProtocol,
    economy: EconomyService,
    vk_user_id: int,
    vk_group_id: int,
    vk_post_id: int,
    action_type: str,
    label_ru: str,
) -> None:
    res = await economy.reward_social_action(
        vk_user_id=vk_user_id,
        vk_group_id=vk_group_id,
        vk_post_id=vk_post_id,
        action_type=action_type,  # type: ignore
    )
    if res and res.awarded:
        user = await storage.get_user(vk_id=vk_user_id)
        if user:
            await send_to_user(
                user,
                f"🪙 <b>+{res.coins_delta} монет</b> за {label_ru} в группе фонда!\n"
                f"Текущий баланс: <b>{res.new_balance}</b> монет.",
            )

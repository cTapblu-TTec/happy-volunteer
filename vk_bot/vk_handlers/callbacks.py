import json
from vkbottle.bot import Blueprint, MessageEvent
from vkbottle_types.events import GroupEventType

from database.models import User
from database.storage import StorageProtocol
from general_work.general import general_handler
from tg_bot.handlers.h_bot_menu import get_group_button_list
from vk_bot.keyboards import get_vk_reply_kb
from vk_bot.vk_handlers.settings import handle_settings_callback

bp = Blueprint("vk_callbacks")


@bp.on.raw_event(GroupEventType.MESSAGE_EVENT, dataclass=MessageEvent)
async def vk_callback_handler(event: MessageEvent, user: User, storage: StorageProtocol):
    """Единый обработчик нажатий инлайн-кнопок в ВК."""
    raw_payload = event.object.payload
    payload = json.loads(raw_payload) if isinstance(raw_payload, str) else (raw_payload or {})
    cmd = payload.get("cmd")
    api = event.ctx_api

    if cmd == "group":
        if not user.vk_first_name or not user.vk_last_name:
            try:
                vk_profiles = await api.users.get(user_ids=[user.vk_id])
                if vk_profiles:
                    user.vk_first_name = vk_profiles[0].first_name
                    user.vk_last_name = vk_profiles[0].last_name
            except Exception:
                pass

        group_name = payload.get("name")
        btn_names = await get_group_button_list(group_name, user.name or "unknown", False, storage)
        kb_rows = [['Мои настройки', 'Выбор группы кнопок']]
        for i in range(0, len(btn_names), 2):
            kb_rows.append(btn_names[i:i + 2])

        await api.messages.send(
            user_id=user.vk_id,
            message=f"📂 Группа: {group_name}",
            random_id=0,
            keyboard=get_vk_reply_kb(kb_rows)
        )
        user.menu = group_name
        await storage.save_user(user)

    elif cmd == "blocks":
        btn_name = payload.get("btn")
        blocks = int(payload.get("cnt", 1))
        await general_handler(text=btn_name, storage=storage, user=user, blocks=blocks, vk_api=api)

    else:
        await handle_settings_callback(cmd, api, user, storage)

    await event.send_empty_answer()


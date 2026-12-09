import re
from config import config

def strip_html(text: str) -> str:
    """Убирает HTML-теги (<b>, <code>, <i>) для отправки в ВК."""
    return re.sub(r'<[^>]+>', '', text)

async def send_to_user(user, text: str, tg_kb=None, vk_kb=None, vk_api=None):
    """Единая точка отправки контента пользователю в TG или VK."""
    api = vk_api or getattr(config, "vk_api", None)

    if vk_api and user.vk_id:
        await vk_api.messages.send(
            user_id=user.vk_id,
            message=strip_html(text),
            random_id=0,
            keyboard=vk_kb
        )
    elif user.tg_id and config.bot:
        await config.bot.send_message(
            chat_id=user.tg_id,
            text=text,
            reply_markup=tg_kb
        )
    elif user.vk_id and api:
        await api.messages.send(
            user_id=user.vk_id,
            message=strip_html(text),
            random_id=0,
            keyboard=vk_kb
        )

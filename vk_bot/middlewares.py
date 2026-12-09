from typing import Optional
from vkbottle import BaseMiddleware
from vkbottle.bot import Message, MessageEvent

from database.models import User
from database.storage import StorageProtocol


class VkRoleMiddleware(BaseMiddleware):
    storage: Optional[StorageProtocol] = None

    def __init__(self, event, view):
        super().__init__(event, view)

    async def pre(self):
        if isinstance(self.event, Message):
            vk_id = self.event.from_id
        elif isinstance(self.event, MessageEvent):
            vk_id = self.event.object.user_id
        elif isinstance(self.event, dict):
            obj = self.event.get("object", {})
            vk_id = obj.get("user_id") or obj.get("message", {}).get("from_id")
        else:
            vk_id = getattr(self.event, "from_id", None) or getattr(getattr(self.event, "object", None), "user_id", None)

        if not vk_id:
            self.stop("Не удалось определить vk_id")
            return

        user = await self.storage.get_user(vk_id=vk_id)

        if not user:
            user = User(vk_id=vk_id, role="guest", name=f"vk_{vk_id}")
        else:
            user.role = "user"

        self.send({"user": user, "storage": self.storage})

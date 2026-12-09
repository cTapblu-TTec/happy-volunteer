import logging
from typing import Callable, Dict, Any, Awaitable, Optional, List

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery

from database.models import User
from database.storage import StorageProtocol
from utils.bot_utils import update_user_fields, gen_name
from utils.log import log

logger = logging.getLogger(__name__)


class Event:
    """Объект для передачи сигналов из хендлера обратно в middleware."""

    def __init__(self):
        self.log_text: Optional[str] = None
        self.need_reload_storage: bool = False


class EventMiddleware(BaseMiddleware):
    async def __call__(
            self,
            handler: Callable[[Message | CallbackQuery, Dict[str, Any]], Awaitable[Any]],
            event: Message | CallbackQuery,
            data: Dict[str, Any]
    ) -> Any:
        event_signal = Event()
        data['event_signal'] = event_signal

        result = await handler(event, data)

        if event_signal.log_text:
            await log.write(event_signal.log_text)

        if event_signal.need_reload_storage:
            storage: StorageProtocol = data['storage']
            await storage.reload_cache()

        return result


class RoleMiddleware(BaseMiddleware):
    async def __call__(
            self,
            handler: Callable[[Message | CallbackQuery, Dict[str, Any]], Awaitable[Any]],
            event: Message | CallbackQuery,
            data: Dict[str, Any]
    ) -> Any:
        from_user = data.get('event_from_user')
        if not from_user:
            return await handler(event, data)

        storage: StorageProtocol = data['storage']
        admins: List[int] = data['admins']

        existing_user = await storage.get_user(tg_id=from_user.id)
        user = update_user_fields(from_user, existing_user or User())

        user.role = "guest"

        if from_user.id in admins:
            user.role = "admin"
            if not user.id:
                user.name = gen_name(user)
                await storage.save_user(user, immediate=True)

        elif storage.is_moderator(from_user.id):
            user.role = "moderator"

        elif existing_user is not None:
            user.role = "user"

        data['user'] = user

        return await handler(event, data)

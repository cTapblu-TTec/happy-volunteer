import logging

from aiogram.filters import Filter
from aiogram.types import Message, CallbackQuery

from database.models import User
from database.storage import StorageProtocol

logger = logging.getLogger(__name__)


class FilterModerAcces(Filter):
    """
    Фильтр для проверки специфических прав модератора.
    Пример: FilterModerAcces('access_to_files_tools')
    """

    def __init__(self, access_attr: str) -> None:
        self.access_attr = access_attr

    async def __call__(self, event: Message | CallbackQuery, storage: StorageProtocol, user: User) -> bool:
        if user.role == 'admin':
            return True

        if user.role != 'moderator':
            return False

        moder_data = await storage.get_moderator(user.id)
        if not moder_data:
            return False

        has_access = getattr(moder_data, self.access_attr, False)
        return bool(has_access)


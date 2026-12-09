from aiogram.filters import Filter
from aiogram.types import Message, CallbackQuery

from database.models import User, Group
from database.storage import StorageProtocol


class FilterRole(Filter):
    """Проверка роли пользователя (admin, moderator, user, guest)."""

    def __init__(self, role: str) -> None:
        self.role = role

    async def __call__(self, update: Message | CallbackQuery, user: User) -> bool:
        return user.role == self.role


class BaseGroupAccess:
    """Вспомогательный класс для проверки прав доступа к группе."""

    @staticmethod
    def has_access(group: Group | None, user: User) -> bool:
        if not group:
            return False

        if not group.hidden:
            return True

        if user.role == 'admin':
            return True

        if group.allowed_users and user.name in group.allowed_users:
            return True

        return False


class FilterForBattonsMenu(Filter):
    """Фильтр для текстовых кнопок меню и команд групп."""

    async def __call__(self, message: Message, storage: StorageProtocol, user: User) -> bool:
        text = message.text
        if not text or user.role == 'guest':
            return False

        if text == 'Назад':
            return True

        if text.startswith('/') and len(text) > 1:
            en_name = text[1:]
            group = await storage.get_group(en_name=en_name)
            return BaseGroupAccess.has_access(group, user)

        group = await storage.get_group(name=text)
        return BaseGroupAccess.has_access(group, user)


class CallFilterForBattonsMenu(Filter):
    """Фильтр для инлайн-кнопок выбора группы."""

    async def __call__(self, callback: CallbackQuery, storage: StorageProtocol, user: User) -> bool:
        if not callback.data or '/' not in callback.data:
            return False

        prefix, group_name = callback.data.split('/', 1)
        if prefix == 'menu_groups':
            group = await storage.get_group(name=group_name)
            return BaseGroupAccess.has_access(group, user)

        return False


class CallFilter(Filter):
    """Универсальный фильтр для callback по префиксу (напр. 'ask_blocks')."""

    def __init__(self, startswith: str) -> None:
        self.startswith = startswith

    async def __call__(self, callback: CallbackQuery) -> bool:
        if not callback.data or '/' not in callback.data:
            return False

        return callback.data.startswith(f"{self.startswith}/")


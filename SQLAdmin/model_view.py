import logging
from typing import Any

from sqladmin import ModelView
from starlette.requests import Request

from database.storage import StorageProtocol
from utils.log import log

logger = logging.getLogger("admin_cache")


class MyModelView(ModelView):
    """
    Базовый класс для всех View в админке.
    Автоматически синхронизирует BotStorage при любых изменениях.
    """
    storage: StorageProtocol | None = None

    async def _sync_cache(self) -> None:
        """Вспомогательный метод для обновления кэша с обработкой ошибок."""
        if self.storage:
            try:
                await self.storage.reload_cache()
                logger.info(f"Кэш BotStorage успешно обновлен после действия в {self.identity}")
            except Exception as e:
                logger.error(f"Ошибка при обновлении кэша в {self.identity}: {e}")
        else:
            logger.warning(f"BotStorage не проброшен в {self.identity}, кэш не обновлен.")

    async def on_model_change(self, data: dict, model: Any, is_created: bool, request: Request) -> None:
        if self.storage:
            await self.storage.shutdown()

    async def after_model_change(self, data: dict, model: Any, is_created: bool, request: Request) -> None:
        action_type = "Создано" if is_created else "Изменено"
        item_label = getattr(model, "name", None) or getattr(model, "id", "")
        await log.write(f"Admin [WEB]: {action_type} в «{self.name_plural}» -> {item_label}", user="admin")
        await self._sync_cache()

    async def after_model_delete(self, model: Any, request: Request) -> None:
        item_label = getattr(model, "name", None) or getattr(model, "id", "")
        await log.write(f"Admin [WEB]: Удалено из «{self.name_plural}» -> {item_label}", user="admin")
        await self._sync_cache()

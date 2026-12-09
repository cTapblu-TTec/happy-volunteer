import asyncio
import logging
from typing import Any
from database.abstract_layer import Database

logger = logging.getLogger(__name__)


class SendBuffer:
    def __init__(self, db: Database):
        self.db = db
        self._data = {
            "users": {},
            "buttons": {},
            "files": {},
        }
        self._lock = asyncio.Lock()
        self._flush_task: asyncio.Task | None = None

    async def write(self, attr: str, key: Any, value: Any):
        await self.batch_write(attr, [(key, value)])

    async def batch_write(self, attr: str, items: list[tuple]):
        if attr not in self._data:
            logger.warning(f"Категория '{attr}' не буферизуется, сохраняйте напрямую в БД.")
            return
        if not items:
            return

        async with self._lock:
            for key, value in items:
                self._data[attr][key] = value

            # Запускаем таймер, только если задача еще не работает
            if self._flush_task is None or self._flush_task.done():
                self._flush_task = asyncio.create_task(self._delayed_flush())

    async def _delayed_flush(self):
        await asyncio.sleep(0.5)
        await self.flush()

    async def flush(self):
        """Немедленный сброс буфера в БД (вызывается по таймеру и при остановке бота)."""
        async with self._lock:
            u = self._data["users"].copy()
            b = self._data["buttons"].copy()
            f = self._data["files"].copy()

            self._data["users"].clear()
            self._data["buttons"].clear()
            self._data["files"].clear()

        if u or b or f:
            try:
                await self.db.write_bufer(u, b, f)
            except Exception as e:
                logger.error(f"Ошибка записи буфера в БД: {e}. Возвращаем данные в очередь.")
                # Возвращаем несохраненные данные обратно, если за это время не пришли более свежие
                async with self._lock:
                    for k, v in u.items():
                        self._data["users"].setdefault(k, v)
                    for k, v in b.items():
                        self._data["buttons"].setdefault(k, v)
                    for k, v in f.items():
                        self._data["files"].setdefault(k, v)

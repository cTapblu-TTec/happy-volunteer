import asyncio
import logging
import os
from datetime import datetime

from config.config import settings, bot
from utils.bot_utils import safe_tg_send

logger = logging.getLogger(__name__)

USERS_LOG_PATH = os.path.join("logs", "users_actions.log")
ADMIN_LOG_PATH = os.path.join("logs", "admin_actions.log")


async def compress_log_text(text: str) -> str:
    """Группирует одинаковые строки в логе (например: '2х - Кнопка 1')."""
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    if not lines:
        return ""

    counts = {}
    order = []

    for line in lines:
        if line not in counts:
            order.append(line)
            counts[line] = 1
        else:
            counts[line] += 1

    result = []
    for line in order:
        count = counts[line]
        prefix = f"{count}х - " if count > 1 else ""
        result.append(f"{prefix}{line}")

    return "\n".join(result)


def _append_to_file_sync(path: str, entry: str):
    """Синхронная дозапись события в указанный файл лога."""
    os.makedirs("logs", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(entry + "\n")


class LogManager:
    def __init__(self):
        self._buffers = {}
        self._locks = {}
        self._tasks = {}

    async def _get_lock(self, user: str) -> asyncio.Lock:
        if user not in self._locks:
            self._locks[user] = asyncio.Lock()
        return self._locks[user]

    async def write(self, text: str, user: str = 'user'):
        """Публичный метод записи лога."""
        target = 'admin' if (user == 'admin' or text.lower().startswith('admin:')) else user
        await self._add_to_buffer(target, text)

    async def _add_to_buffer(self, user: str, text: str):
        lock = await self._get_lock(user)
        async with lock:
            current_text = self._buffers.get(user, "")
            new_text = current_text + text + "\n"
            self._buffers[user] = new_text

            if not current_text:
                self._tasks[user] = asyncio.create_task(self._start_waiter(user))

            if len(new_text) > 1500:
                if user in self._tasks:
                    self._tasks[user].cancel()
                await self._send_now(user)

    async def _start_waiter(self, user: str):
        """Таймер накопления логов."""
        delay = 1 if user == 'admin' else 60
        try:
            await asyncio.sleep(delay)
            await self._send_now(user)
        except asyncio.CancelledError:
            pass

    async def _send_now(self, user: str):
        """Запись в соответствующий файл лога и дублирование в Telegram (если активен)."""
        lock = await self._get_lock(user)
        async with lock:
            message_text = self._buffers.get(user, "").strip()
            if not message_text:
                return
            self._buffers[user] = ""

        now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        compressed = await compress_log_text(message_text)

        # 1. Запись в соответствующий файл для веб-админки
        try:
            if user == 'admin':
                file_entry = f"[{now_str}] " + " | ".join(message_text.splitlines())
                await asyncio.to_thread(_append_to_file_sync, ADMIN_LOG_PATH, file_entry)
            else:
                file_entry = f"[{now_str}] [{user}] " + " | ".join(compressed.splitlines())
                await asyncio.to_thread(_append_to_file_sync, USERS_LOG_PATH, file_entry)
        except Exception as e:
            logger.error(f"Ошибка записи в файл лога для {user}: {e}")

        # 2. Дублирование в Telegram, если бот запущен
        if not bot:
            return

        try:
            if user == 'admin' and settings.ADMIN_LOG_CHAT:
                await safe_tg_send(bot.send_message(settings.ADMIN_LOG_CHAT, message_text))
            elif settings.LOG_CHAT:
                final_text = f"👤 <b>{user}:</b>\n{compressed}"
                await safe_tg_send(bot.send_message(settings.LOG_CHAT, final_text, parse_mode="HTML"))
        except Exception as e:
            logger.error(f"Ошибка отправки лога в TG для {user}: {e}")

    async def flush_all(self):
        """Экстренная отправка всех логов при выключении бота."""
        for task in self._tasks.values():
            if not task.done():
                task.cancel()
        users = list(self._buffers.keys())
        for user in users:
            await self._send_now(user)


log = LogManager()

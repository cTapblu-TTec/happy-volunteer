import asyncio
import logging

from database.models import DayStatistic, Button, User
from database.storage import StorageProtocol
from general_work.ai_get_text import get_ai_template
from general_work.get_text import get_link_list
from utils.bot_utils import get_reply_kb, notify_admins
from utils.log import log
from utils.messenger import send_to_user
from vk_bot.keyboards import get_vk_reply_kb
from utils.medals_service import process_click_achievements

logger = logging.getLogger(__name__)


async def get_block(button: Button, user: User, storage: StorageProtocol):
    """Собирает текстовый блок: Номер + Шаблон + Ссылки."""
    parts = []

    # 1. ЛОГИКА НОМЕРА (ИНКРЕМЕНТ)
    if button.num_block:
        prefix = f"{button.num_block} {button.name_block}" if button.name_block else f"{button.num_block}"
        parts.append(prefix)
        button.num_block += 1
        await storage.save_button(button)
    elif button.name_block:
        parts.append(button.name_block)

    # 2. ШАБЛОН (ИИ)
    if button.shablon_file:
        template_text = await get_ai_template(button.shablon_file.name, user.child_name or '')
        if template_text:
            parts.append(template_text)
        await storage.save_user(user)

    # 3. ССЫЛКИ (МЕТКИ)
    if button.work_file:
        file_obj = await storage.get_file(button.work_file.name) or button.work_file
        try:
            links, file_obj.num_line = await get_link_list(file_obj.name, file_obj.num_line, button.size_blok)
            if links:
                parts.append(links)
            await storage.save_file(file_obj)
        except Exception as e:
            logger.error(f"Ошибка получения ссылок: {e}")
            await notify_admins(f"Ошибка в файле {file_obj.name}: проверьте базу")

    return "\n".join(parts) if parts else ""


async def general_handler(text: str, storage: StorageProtocol, user: User, blocks: int = 1, vk_api=None):
    """Универсальная логика обработки кнопки для Telegram и VK."""
    button_name = text

    if ' Х' in text:
        try:
            name_part, count_part = text.rsplit(' Х', 1)
            if count_part.isdigit():
                button_name = name_part
                blocks = min(max(int(count_part), 1), 10)
        except ValueError:
            pass

    button = await storage.get_button(button_name)
    if not button:
        await send_to_user(user, f'Кнопка "{button_name}" не найдена', vk_api=vk_api)
        return

    kb_text = f"{button_name} Х{blocks}"
    kb_rows = [['Назад', kb_text]]
    tg_keyboard = get_reply_kb(kb_rows)
    vk_keyboard = get_vk_reply_kb(kb_rows) if vk_api else None

    for i in range(blocks):
        block_content = await get_block(button, user, storage)
        if vk_api and i < blocks - 1:
            await asyncio.sleep(0.35)
        if not block_content:
            await send_to_user(user, 'Пустой блок. Настройте кнопку.', vk_api=vk_api)
            return

        await send_to_user(
            user=user,
            text=block_content,
            tg_kb=tg_keyboard if i == 0 else None,
            vk_kb=vk_keyboard if i == 0 else None,
            vk_api=vk_api
        )

    user.last_button = button_name
    await storage.save_user(user)

    # СТАТИСТИКА
    event = DayStatistic(
        clicks=blocks,
        motive=button.motive.name if button.motive else "None",
        user_id=user.id,
        button_name=button.name,
        links=(button.size_blok or 0) * blocks,
        template=bool(button.shablon_file_id),
        statistical=button.statistical
    )

    asyncio.create_task(process_click_achievements(
        storage=storage, user=user, motive=button.motive.name if button.motive else "None", blocks=blocks, vk_api=vk_api
    ))

    try:
        asyncio.create_task(storage.write_stat(event))
    except Exception as e:
        logger.error(f"Ошибка фоновой записи статистики: {e}")

    # ЛОГИРОВАНИЕ
    log_info = f"{button_name} Х{blocks}"
    if button.work_file:
        actual_file = await storage.get_file(button.work_file.name) or button.work_file
        log_info += f" - стр: {actual_file.num_line}"

    asyncio.create_task(log.write(text=log_info, user=user.name or str(user.id)))


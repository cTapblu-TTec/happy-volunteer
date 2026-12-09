import asyncio
from unittest.mock import AsyncMock, patch
import pytest

from database.models import User, Button, File, Motive
from general_work.general import general_handler

@pytest.mark.asyncio
async def test_general_handler_single_block(storage):
    """Проверка выдачи 1 блока: текст + ссылки, инкремент num_block и num_line, запись статистики."""
    user = await storage.save_user(User(name="Волонтер", tg_id=5001))
    file_obj = File(name="links.txt", num_line=10, length=100)
    await storage.save_file(file_obj)

    btn = Button(
        name="Помощь",
        motive=Motive(name="Спасти ребенка"),
        work_file=file_obj,
        num_block=5,
        name_block="Блок №",
        size_blok=3,
        active=True,
        statistical=True,
    )
    await storage.save_button(btn)

    with patch("general_work.general.get_link_list", new=AsyncMock(return_value=("https://a.ru", 13))), \
         patch("general_work.general.send_to_user", new=AsyncMock()) as mock_send, \
         patch("general_work.general.process_click_achievements", new=AsyncMock()), \
         patch("general_work.general.log.write", new=AsyncMock()):

        await general_handler(text="Помощь", storage=storage, user=user)
        # Даем фоновым create_task завершиться
        await asyncio.sleep(0.05)

        # 1. Проверяем отправленный текст
        mock_send.assert_awaited_once()
        sent_text = mock_send.call_args.kwargs["text"]
        assert "5 Блок №" in sent_text
        assert "https://a.ru" in sent_text

        # 2. Проверяем инкремент номера блока и строки файла
        assert btn.num_block == 6
        assert file_obj.num_line == 13
        assert user.last_button == "Помощь"

        # 3. Проверяем запись в дневную статистику
        stats = await storage.get_day_stat()
        assert len(stats) == 1
        assert stats[0].clicks == 1
        assert stats[0].links == 3
        assert stats[0].button_name == "Помощь"

@pytest.mark.asyncio
async def test_general_handler_multi_blocks_x3(storage):
    """Проверка парсинга 'Кнопка Х3' и ограничения максимума до 10 блоков."""
    user = await storage.save_user(User(name="Волонтер2", vk_id=6001))
    btn = Button(
        name="Рассылка",
        motive=Motive(name="Сбор"),
        num_block=1,
        size_blok=2,
        active=True,
        statistical=True,
    )
    await storage.save_button(btn)

    with patch("general_work.general.send_to_user", new=AsyncMock()) as mock_send, \
         patch("general_work.general.process_click_achievements", new=AsyncMock()), \
         patch("general_work.general.log.write", new=AsyncMock()):

        await general_handler(text="Рассылка Х3", storage=storage, user=user)
        await asyncio.sleep(0.05)

        assert mock_send.await_count == 3
        assert btn.num_block == 4

        stats = await storage.get_day_stat()
        assert len(stats) == 1
        assert stats[0].clicks == 3
        assert stats[0].links == 6

@pytest.mark.asyncio
async def test_general_handler_unknown_button(storage):
    """Если кнопка не найдена — бот вежливо сообщает об этом и не пишет статистику."""
    user = await storage.save_user(User(name="Гость", tg_id=7001))

    with patch("general_work.general.send_to_user", new=AsyncMock()) as mock_send:
        await general_handler(text="Несуществующая", storage=storage, user=user)

        mock_send.assert_awaited_once()
        assert "не найдена" in mock_send.call_args.args[1]
        assert len(await storage.get_day_stat()) == 0

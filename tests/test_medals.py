from unittest.mock import AsyncMock, patch
import pytest

from database.models import User, DayStatistic
from utils.medals_service import (
    ensure_default_medals,
    process_click_achievements,
    award_daily_medals,
    format_medals_showcase, check_and_update_rank,
)

@pytest.mark.asyncio
async def test_first_step_and_bulk_achievements(storage):
    await ensure_default_medals(storage)
    user = await storage.save_user(User(name="Алиса", tg_id=1001))

    with patch("utils.medals_service.send_to_user", new=AsyncMock()) as mock_send, \
         patch("utils.medals_service.log.write", new=AsyncMock()):

        # Первый клик сразу на Х10 блоков -> должен дать "Первый шаг" и "Оптовик"
        await process_click_achievements(storage, user, motive="Помощь", blocks=10)

        medals = await storage.get_user_medals(user.id)
        codes = {um.medal.code for um in medals}
        assert "first_step" in codes
        assert "bulk_master" in codes
        assert len(medals) == 2
        assert mock_send.await_count == 2

        # Повторный клик на Х10 не должен дублировать разовые достижения
        await process_click_achievements(storage, user, motive="Помощь", blocks=10)
        medals_after = await storage.get_user_medals(user.id)
        assert len(medals_after) == 2

@pytest.mark.asyncio
async def test_clicks_100_milestone(storage):
    await ensure_default_medals(storage)
    user = await storage.save_user(User(name="Боб", vk_id=2002))

    with patch("utils.medals_service.send_to_user", new=AsyncMock()), \
         patch("utils.medals_service.log.write", new=AsyncMock()):

        await process_click_achievements(storage, user, motive="Помощь", blocks=99)
        codes = {um.medal.code for um in await storage.get_user_medals(user.id)}
        assert "clicks_100" not in codes

        # 100-й блок открывает "🚀 Втянулся"
        await process_click_achievements(storage, user, motive="Помощь", blocks=1)
        codes = {um.medal.code for um in await storage.get_user_medals(user.id)}
        assert "clicks_100" in codes

@pytest.mark.asyncio
async def test_daily_medals_and_showcase(storage):
    await ensure_default_medals(storage)
    u1 = await storage.save_user(User(name="Лидер", tg_id=3001))
    u2 = await storage.save_user(User(name="Второй", vk_id=3002))

    await storage.write_stat(DayStatistic(user_id=u1.id, button_name="btn1", motive="m", clicks=60, statistical=True))
    await storage.write_stat(DayStatistic(user_id=u2.id, button_name="btn1", motive="m", clicks=15, statistical=True))

    with patch("utils.medals_service.send_to_user", new=AsyncMock()), \
            patch("utils.medals_service.bot.send_message", new=AsyncMock()), \
            patch("utils.medals_service.safe_tg_send", new=AsyncMock()), \
            patch("utils.medals_service.log.write", new=AsyncMock()):
        await award_daily_medals(storage)

    u1_codes = {um.medal.code for um in await storage.get_user_medals(u1.id)}
    u2_codes = {um.medal.code for um in await storage.get_user_medals(u2.id)}

    assert "daily_top_1" in u1_codes
    assert "daily_sprinter" in u1_codes  # 60 >= 50
    assert "daily_top_2" in u2_codes
    assert "daily_sprinter" not in u2_codes

    showcase = await format_medals_showcase(storage, u1.id)
    assert "Лидер дня" in showcase
    assert "Спринтер дня" in showcase
    assert "Последние 5 наград" in showcase

@pytest.mark.asyncio
async def test_auto_rank_progression_and_custom_protection(storage):
    """Проверка автоматического роста звания и защиты ручного звания от перезаписи."""
    await ensure_default_medals(storage)
    user = await storage.save_user(User(name="Карьерист", tg_id=4001))
    m1 = await storage.get_medal("daily_top_1")

    with patch("utils.medals_service.send_to_user", new=AsyncMock()), \
         patch("utils.medals_service.log.write", new=AsyncMock()):

        # 1 медаль -> 🌱 Новичок
        await storage.award_medal(user.id, m1.id)
        await check_and_update_rank(storage, user)
        assert user.rank == "🌱 Новичок"

        # Еще 2 медали (итого 3) -> 🌿 Активист
        await storage.award_medal(user.id, m1.id)
        await storage.award_medal(user.id, m1.id)
        await check_and_update_rank(storage, user)
        assert user.rank == "🌿 Активист"

        # Админ назначил особое звание -> автоматика не должна его затереть
        user.rank = "👑 Почетный координатор"
        await storage.award_medal(user.id, m1.id)
        await check_and_update_rank(storage, user)
        assert user.rank == "👑 Почетный координатор"


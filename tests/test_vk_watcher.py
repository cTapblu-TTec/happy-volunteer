from unittest.mock import AsyncMock, patch
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from api.vk_callback import vk_callback_router
from database.models import User
from services.economy import EconomyService
from services.vk_watcher import sync_vk_likes_job


def _make_test_app(storage):
    app = FastAPI()
    app.state.storage = storage
    app.state.economy = EconomyService(storage)
    app.include_router(vk_callback_router)
    return app


@pytest.mark.asyncio
async def test_vk_callback_confirmation_and_secret(storage):
    storage.organizations[1].vk_confirmation_token = "confirm_xyz_123"
    storage.organizations[1].vk_secret_key = "super_secret"
    app = _make_test_app(storage)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Неверный secret -> 403
        bad = await client.post(
            "/api/v1/vk/callback",
            json={"type": "confirmation", "group_id": 100500, "secret": "wrong"},
        )
        assert bad.status_code == 403

        # 2. Валидный confirmation -> возвращает токен подтверждения
        ok = await client.post(
            "/api/v1/vk/callback",
            json={"type": "confirmation", "group_id": 100500, "secret": "super_secret"},
        )
        assert ok.status_code == 200
        assert ok.text == "confirm_xyz_123"


@pytest.mark.asyncio
async def test_vk_callback_repost_and_comment(storage):
    user = User(id=5, name="Игорь", vk_id=555111, org_id=1, coins_balance=0)
    await storage.save_user(user, immediate=True)
    app = _make_test_app(storage)

    transport = ASGITransport(app=app)
    with patch("api.vk_callback.send_to_user", new=AsyncMock()) as mock_notify:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Репост поста #77 -> +15 монет
            r1 = await client.post(
                "/api/v1/vk/callback",
                json={
                    "type": "wall_repost",
                    "group_id": 100500,
                    "object": {"from_id": 555111, "id": 999, "copy_history": [{"id": 77}]},
                },
            )
            assert r1.text == "ok"
            assert user.coins_balance == 15

            # 2. Комментарий к посту #77 -> +10 монет
            r2 = await client.post(
                "/api/v1/vk/callback",
                json={
                    "type": "wall_reply_new",
                    "group_id": 100500,
                    "object": {"from_id": 555111, "post_id": 77, "text": "Молодцы!"},
                },
            )
            assert r2.text == "ok"
            assert user.coins_balance == 25
            assert mock_notify.await_count == 2


@pytest.mark.asyncio
async def test_vk_watcher_batch_likes_sync(storage):
    u1 = User(id=6, name="Елена", vk_id=666222, org_id=1, coins_balance=0)
    await storage.save_user(u1, immediate=True)

    fake_batch = [
        {"post_id": 101, "user_ids": [666222, 999999]},  # 999999 — посторонний юзер ВК
        {"post_id": 102, "user_ids": [666222]},
    ]

    with patch("services.vk_watcher._fetch_group_likes_batch", new=AsyncMock(return_value=fake_batch)), \
         patch("services.vk_watcher.send_to_user", new=AsyncMock()) as mock_notify:
        awarded = await sync_vk_likes_job(storage, service_token="test_token")
        assert awarded == 2
        assert u1.coins_balance == 10  # 2 лайка * 5 монет
        assert mock_notify.await_count == 2

        # Повторный прогон не начисляет монеты за те же посты
        awarded_again = await sync_vk_likes_job(storage, service_token="test_token")
        assert awarded_again == 0
        assert u1.coins_balance == 10

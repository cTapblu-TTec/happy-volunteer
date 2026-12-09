from types import SimpleNamespace
from typing import Any, cast
import pytest

from database.models import User, Group, Button
from tg_bot.filters.base_filters import FilterForBattonsMenu
from tg_bot.filters.user_filters import FilterForAskHowManyBlocks
from tg_bot.handlers.h_guest import process_guest_access
from vk_bot.vk_handlers.menu_and_buttons import vk_menu_router
from unittest.mock import AsyncMock, MagicMock
from aiogram.types import Message

def _tg_msg(text: str) -> Any:
    msg = MagicMock(spec=Message)
    msg.text = text
    msg.answer = AsyncMock()
    return msg


def _vk_msg(text: str, ctx_api: Any) -> Any:
    return cast(Any, SimpleNamespace(text=text, answer=AsyncMock(), ctx_api=ctx_api))

@pytest.mark.asyncio
async def test_group_menu_filter_access(storage):
    """Проверка доступа к открытым и скрытым группам в FilterForBattonsMenu."""
    await storage.save_group(Group(name="Общая", en_name="common", hidden=False))
    await storage.save_group(Group(name="VIP", en_name="vip", hidden=True, allowed_users="Денис"))

    flt = FilterForBattonsMenu()

    guest = User(name="Гость", role="guest")
    regular = User(name="Иван", role="user")
    vip_user = User(name="Денис", role="user")
    admin = User(name="Админ", role="admin")

    # Гость не проходит даже в открытую группу
    assert await flt(_tg_msg("Общая"), storage, guest) is False

    # Обычный юзер видит открытую (по имени и по /en_name), но не видит VIP
    assert await flt(_tg_msg("Общая"), storage, regular) is True
    assert await flt(_tg_msg("/common"), storage, regular) is True
    assert await flt(_tg_msg("VIP"), storage, regular) is False

    # Пользователь из allowed_users и админ видят скрытую группу
    assert await flt(_tg_msg("VIP"), storage, vip_user) is True
    assert await flt(_tg_msg("/vip"), storage, admin) is True

@pytest.mark.asyncio
async def test_ask_how_many_blocks_filter(storage):
    """Проверка перехвата нажатия при включенном режиме 'Много блоков'."""
    await storage.save_button(Button(name="Помощь", motive_id=1, active=True))
    flt = FilterForAskHowManyBlocks()

    user_multi = User(name="Алиса", use_many_blocks=True)
    user_single = User(name="Боб", use_many_blocks=False)

    # При включенном режиме и обычном названии -> спрашиваем количество
    assert await flt(_tg_msg("Помощь"), storage, user_multi) is True
    # Если количество уже указано ('Х3') -> не перехватываем, идет сразу в general_handler
    assert await flt(_tg_msg("Помощь Х3"), storage, user_multi) is False
    # При выключенном режиме -> не перехватываем
    assert await flt(_tg_msg("Помощь"), storage, user_single) is False

@pytest.mark.asyncio
async def test_tg_guest_handler_deduplication(storage):
    """Повторные сообщения от гостя в TG не должны плодить дубли в таблице guests."""
    guest_user = User(tg_id=8800, tg_user_name="new_guest", role="guest")
    fake_msg = _tg_msg("/start")

    from unittest.mock import patch
    with patch("tg_bot.handlers.h_guest.log.write", new=AsyncMock()):
        await process_guest_access(fake_msg, storage, guest_user)
        await process_guest_access(fake_msg, storage, guest_user)

    assert len(storage.guests) == 1
    assert fake_msg.answer.await_count == 2

@pytest.mark.asyncio
async def test_vk_menu_router_guest_and_multi_blocks(storage):
    """Проверка VK-роутера: запись нового гостя и показ клавиатуры выбора 1..10 для волонтера."""
    await storage.save_button(Button(name="Рассылка", motive_id=1, active=True))

    # 1. Новый гость в ВК
    vk_guest = User(vk_id=9900, name="vk_9900", role="guest")
    mock_api = SimpleNamespace(users=SimpleNamespace(get=AsyncMock(return_value=[
        SimpleNamespace(first_name="Олег", last_name="Смирнов")
    ])))
    msg_guest = _vk_msg("Начать", mock_api)

    await vk_menu_router(msg_guest, vk_guest, storage)
    saved_guest = await storage.get_guest(vk_id=9900)
    assert saved_guest is not None
    assert saved_guest.vk_first_name == "Олег"
    assert "нет доступа" in msg_guest.answer.call_args.args[0]

    # 2. Активный волонтер ВК нажимает кнопку с включенным режимом выбора блоков
    vk_vol = User(id=1, vk_id=9901, name="Олег Смирнов", role="user", use_many_blocks=True)
    msg_vol = _vk_msg("Рассылка", mock_api)

    await vk_menu_router(msg_vol, vk_vol, storage)
    assert "сколько блоков выдать" in msg_vol.answer.call_args.args[0]

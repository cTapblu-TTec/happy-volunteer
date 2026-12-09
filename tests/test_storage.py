from unittest.mock import AsyncMock
import pytest

from database.models import User, Guest, File
from database.storage import create_storage


def _make_mock_db():
    db = AsyncMock()
    db.all_users.return_value = []
    db.all_buttons.return_value = []
    db.all_groups.return_value = []
    db.all_files.return_value = []
    db.list_tg_id_moders.return_value = []
    db.all_medals.return_value = []
    db.get_user.return_value = None
    db.get_guest.return_value = None
    db.get_file.return_value = None
    return db


@pytest.mark.asyncio
async def test_storage_user_cache_and_delete():
    """Проверка кэширования юзеров по pk/tg_id/vk_id и очистки индексов при удалении."""
    db = _make_mock_db()
    u1 = User(id=10, name="Денис", tg_id=111, vk_id=222, deleted=False)
    db.all_users.return_value = [u1]

    storage = await create_storage(db)

    # Все 3 способа поиска должны вернуть юзера из RAM без обращения к db.get_user
    assert await storage.get_user(pk=10) is u1
    assert await storage.get_user(tg_id=111) is u1
    assert await storage.get_user(vk_id=222) is u1
    assert db.get_user.await_count == 0

    # Мягкое удаление должно вычистить юзера из всех индексов RAM
    await storage.delete_user(u1)
    assert db.del_user.await_count == 1
    assert await storage.get_user(pk=10) is None
    assert await storage.get_user(tg_id=111) is None
    assert await storage.get_user(vk_id=222) is None


@pytest.mark.asyncio
async def test_storage_approve_guest_and_duplicate_guard():
    """Проверка перевода гостя в пользователи и защиты от дублей."""
    db = _make_mock_db()
    storage = await create_storage(db)

    guest = Guest(id=5, name="Новичок", vk_id=999, vk_first_name="Иван", vk_last_name="Петров")
    db.get_guest.return_value = guest

    async def fake_add_user(u: User):
        u.id = 42

    db.add_user.side_effect = fake_add_user

    # 1. Одобряем нового гостя
    created = await storage.approve_guest(5)
    assert created is not None
    assert created.id == 42
    assert created.vk_first_name == "Иван"
    assert db.del_guest.await_count == 1
    assert await storage.get_user(vk_id=999) is created

    # 2. Повторное одобрение того же vk_id (дубль заявки) не создает второго юзера
    db.add_user.reset_mock()
    db.del_guest.reset_mock()
    duplicate_res = await storage.approve_guest(5)
    assert duplicate_res is created
    assert db.add_user.await_count == 0
    assert db.del_guest.await_count == 1


@pytest.mark.asyncio
async def test_storage_file_cache_invalidation_and_buffer():
    """Проверка: отложенное сохранение не сбрасывает cached_files, а immediate=True — сбрасывает."""
    db = _make_mock_db()
    f_obj = File(id=1, name="text.txt", num_line=5, length=50)
    db.all_files.return_value = [f_obj]

    external_cache = {"text.txt": ["строка 1", "строка 2"], "other.txt": ["строка 3"]}
    storage = await create_storage(db, file_cache_dict=external_cache)
    # При старте reload_cache чистит весь файловый кэш
    assert external_cache == {}

    # Имитируем заполнение кэша при чтении файла и сдвиг строки (immediate=False)
    external_cache["text.txt"] = ["строка 1", "строка 2"]
    f_obj.num_line = 8
    await storage.save_file(f_obj, immediate=False)

    # Кэш строк должен остаться живым, а запись в БД пойдет только после shutdown()
    # Кэш строк должен остаться живым, а запись в БД пойдет только после shutdown()
    assert "text.txt" in external_cache
    assert db.ubd_file.await_count == 0

    calls_before_shutdown = len(db.method_calls)
    await storage.shutdown()
    assert len(db.method_calls) > calls_before_shutdown

    # Перезаливка файла (immediate=True) обязана сбросить кэш конкретного файла и обновить объект из БД
    fresh_file = File(id=1, name="text.txt", num_line=0, length=60)
    db.get_file.return_value = fresh_file
    await storage.save_file(f_obj, immediate=True)

    assert "text.txt" not in external_cache
    assert (await storage.get_file("text.txt")).num_line == 0

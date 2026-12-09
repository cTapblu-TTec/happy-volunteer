from vkbottle.bot import Blueprint, Message

from database.models import User, Guest
from database.storage import StorageProtocol
from general_work.general import general_handler
from tg_bot.handlers.h_bot_menu import get_group_button_list
from vk_bot.keyboards import get_vk_reply_kb, get_vk_inline_kb

bp = Blueprint("vk_menu_and_buttons")


@bp.on.message()
async def vk_menu_router(message: Message, user: User, storage: StorageProtocol):
    """Обработка гостей, навигации по группам и нажатий на кнопки выдачи."""
    text = (message.text or "").strip()

    # 1. Проверка гостя
    if user.role == "guest":
        existing_guest = await storage.get_guest(vk_id=user.vk_id)
        if not existing_guest:
            vk_first, vk_last = None, None
            try:
                vk_profiles = await message.ctx_api.users.get(user_ids=[user.vk_id])
                if vk_profiles:
                    vk_first = vk_profiles[0].first_name
                    vk_last = vk_profiles[0].last_name
            except Exception:
                pass

            full_vk_name = f"{vk_first or ''} {vk_last or ''}".strip() or user.name
            await storage.add_guest(Guest(
                vk_id=user.vk_id,
                vk_first_name=vk_first,
                vk_last_name=vk_last,
                name=full_vk_name,
            ))
        await message.answer("⚠️ Извините, у вас нет доступа к функциям бота.\nОбратитесь к администратору.")
        return

    # 2. Главное меню / Выбор группы кнопок
    if text in ("Начать", "Start", "/start", "Выбор группы кнопок", "Меню"):
        if not user.vk_first_name or not user.vk_last_name:
            try:
                vk_profiles = await message.ctx_api.users.get(user_ids=[user.vk_id])
                if vk_profiles:
                    user.vk_first_name = vk_profiles[0].first_name
                    user.vk_last_name = vk_profiles[0].last_name
                    await storage.save_user(user)
            except Exception:
                pass

        rows = []
        all_groups = await storage.get_all_groups()
        for group in all_groups:
            if not group.hidden or (group.allowed_users and user.name in group.allowed_users):
                rows.append([(group.name, {"cmd": "group", "name": group.name})])
        await message.answer("👋 Добро пожаловать! Выберите группу кнопок:", keyboard=get_vk_inline_kb(rows[:6]))
        return


    # 3. Обработка кнопки «Назад»
    if text == "Назад" and user.menu:
        btn_names = await get_group_button_list(user.menu, user.name or "unknown", False, storage)
        kb_rows = [['Мои настройки', 'Выбор группы кнопок']] + [btn_names[i:i + 2] for i in range(0, len(btn_names), 2)]
        await message.answer(f"📂 Группа: {user.menu}", keyboard=get_vk_reply_kb(kb_rows))
        return

    # 4. Нажатие активной кнопки или повтора («Кнопка Х3»)
    base_name = text.rsplit(' Х', 1)[0] if ' Х' in text else text
    button = await storage.get_button(base_name)
    if button and button.active:
        if ' Х' in text or not user.use_many_blocks:
            await general_handler(text=text, storage=storage, user=user, vk_api=message.ctx_api)
        else:
            rows = [
                [(str(i), {"cmd": "blocks", "btn": button.name, "cnt": i}) for i in range(1, 6)],
                [(str(i), {"cmd": "blocks", "btn": button.name, "cnt": i}) for i in range(6, 11)],
            ]
            await message.answer(f"«{button.name}» — сколько блоков выдать?", keyboard=get_vk_inline_kb(rows))
        return

    # 5. Эхо-ответ на случайный текст с выдачей базовой клавиатуры
    kb_rows = [['Мои настройки', 'Выбор группы кнопок']]
    await message.answer(
        "Используйте кнопки меню ниже 👇",
        keyboard=get_vk_reply_kb(kb_rows)
    )


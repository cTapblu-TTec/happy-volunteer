import re
from vkbottle.bot import Blueprint, Message

from database.models import User
from database.storage import StorageProtocol
from utils.files_utils import get_button_clicks
from utils.log import log
from utils.medals_service import format_medals_showcase, format_leaderboard
from utils.menu_user_utils import button_is_available
from utils.messenger import strip_html
from utils.statistic_utils import get_sorted_stat
from vk_bot.keyboards import get_vk_inline_kb
from vk_bot.vk_handlers import vk_input_states

bp = Blueprint("vk_settings")


def build_settings_kb() -> str:
    rows = [
        [("📊 Статистика за сегодня", {"cmd": "set_stat"})],
        [("🏅 Мои медали", {"cmd": "set_medals"}), ("🏆 Топ-10", {"cmd": "set_leaderboard"})],
        [("💰 Мой баланс", {"cmd": "set_balance"}), ("💸 Донат", {"cmd": "start_donation"})],
        [("📖 Описание кнопок", {"cmd": "set_descr"})],
        [("🏗 Режим выдачи блоков", {"cmd": "set_multi"})],
        [("🏷 Имя в стат.", {"cmd": "set_name_menu"}), ("👶 Имя ребенка", {"cmd": "set_child_menu"})],
    ]
    return get_vk_inline_kb(rows)




def _is_settings_or_input(message: Message) -> bool:
    """Пропускает в settings_bp кнопку 'Мои настройки', команды входа в игру или активный ввод."""
    text = (message.text or "").strip().lower()
    return (
        text in ("мои настройки", "/web", "код", "игра")
        or message.from_id in vk_input_states
    )



@bp.on.message(func=_is_settings_or_input)
async def vk_settings_router(message: Message, user: User, storage: StorageProtocol):
    """Обработка кнопки 'Мои настройки' и режима ввода имени."""
    if user.role == "guest":
        vk_input_states.pop(user.vk_id, None)
        await message.answer("⚠️ Извините, у вас нет доступа к функциям бота.\nОбратитесь к администратору.")
        return

    text = (message.text or "").strip()

    if text.lower() in ("/web", "код", "игра"):
        from config import config
        auth = getattr(config, "auth_service", None)
        if not auth:
            await message.answer("⚠️ Веб-сервер сейчас недоступен.")
            return True
        code = auth.generate_one_time_code(user.id)
        await message.answer(
            f"🌐 Код для входа в 2D-квартал:\n\n{code}\n\nДействует 5 минут."
        )
        return True

    pending_state = vk_input_states.get(user.vk_id)
    if pending_state:
        if text.lower() in ("отмена", "назад", "выбор группы кнопок", "мои настройки", "начать", "/start"):
            vk_input_states.pop(user.vk_id, None)
            await message.answer("❌ Ввод отменен.", keyboard=build_settings_kb())
            return True

        clean_name = text.lstrip("@").strip()
        if pending_state == "stat_name":
            if not (2 <= len(clean_name) <= 15) or not re.match(r"^[a-zA-Zа-яА-Я0-9_ ]+$", clean_name):
                await message.answer("❌ Недопустимое имя! Используйте буквы, цифры и пробелы (2–15 символов) или напишите «Отмена».")
                return True
            old_name = user.name
            user.name = clean_name
            await storage.save_user(user)
            vk_input_states.pop(user.vk_id, None)
            await log.write(f"VK Имя изменено: {old_name} -> {clean_name}", user=str(user.vk_id))
            await message.answer(f"✅ Имя в статистике изменено на: {clean_name}", keyboard=build_settings_kb())
            return True

        if pending_state == "child_name":
            if not (2 <= len(clean_name) <= 15) or not re.match(r"^[a-zA-Zа-яА-Я ]+$", clean_name):
                await message.answer("❌ Недопустимое имя! Используйте только буквы и пробелы (2–15 символов) или напишите «Отмена».")
                return True
            old_child = user.child_name
            user.child_name = clean_name
            await storage.save_user(user)
            vk_input_states.pop(user.vk_id, None)
            await log.write(f"VK Имя ребенка изменено: {old_child} -> {clean_name}", user=str(user.vk_id))
            await message.answer(f"✅ Имя ребенка изменено на: {clean_name}", keyboard=build_settings_kb())
            return True
        if pending_state == "donation_amount":
            raw = text.replace(" ", "")
            if not raw.isdigit() or not (1 <= int(raw) <= 1_000_000):
                await message.answer("❌ Введите сумму в рублях целым числом (от 1 до 1 000 000) или напишите «Отмена».")
                return True
            vk_input_states[user.vk_id] = f"donation_receipt:{int(raw)}"
            await message.answer("📎 Отправьте ссылку на чек/скриншот или краткий комментарий о переводе:")
            return True

        if pending_state.startswith("donation_receipt:"):
            amount_rub = int(pending_state.split(":")[1])
            receipt_ref = text[:500]
            if message.attachments:
                receipt_ref = f"{receipt_ref} [вложений: {len(message.attachments)}]".strip()
            vk_input_states.pop(user.vk_id, None)

            from services.economy import EconomyService
            from utils.donation_notifications import notify_treasurer_new_donation
            eco = EconomyService(storage)
            donation = await eco.submit_donation(
                user_id=user.id, amount_rub=amount_rub, source_platform="vk", receipt_ref=receipt_ref
            )
            await message.answer(
                f"✅ Заявка #{donation.id} на {amount_rub} ₽ ({donation.coins_amount} монет) отправлена казначею!",
                keyboard=build_settings_kb(),
            )
            await notify_treasurer_new_donation(storage, user, donation)
            return True


    if text == "Мои настройки":
        await message.answer("⚙️ Ваши настройки:", keyboard=build_settings_kb())
        return True

    return False

async def handle_settings_callback(cmd: str, api, user: User, storage: StorageProtocol) -> bool:
    """Обработка инлайн-кнопок раздела настроек. Возвращает True, если команда обработана."""
    if cmd == "set_stat":
        statistic = await storage.get_user_day_stat(user.id)
        if not statistic:
            await api.messages.send(user_id=user.vk_id, message="Вы сегодня ничего не брали.", random_id=0)
        else:
            _, list_buttons = await get_sorted_stat(storage, statistic)
            in_stat, not_in_stat = [], []
            for st_butt in list_buttons:
                origin_btn = await storage.get_button(st_butt.name)
                line = f"• {st_butt.name} — {st_butt.clicks}"
                if origin_btn and origin_btn.statistical:
                    in_stat.append(line)
                else:
                    not_in_stat.append(line)

            parts = []
            if in_stat:
                parts.append("📊 В статистике:\n" + "\n".join(in_stat))
            if not_in_stat:
                parts.append("📝 Не в статистике:\n" + "\n".join(not_in_stat))
            await api.messages.send(user_id=user.vk_id, message="\n\n".join(parts) or "Данных нет", random_id=0)
            await log.write("VK Личная статистика", user=user.name or str(user.vk_id))
        return True

    if cmd == "set_descr":
        output = ["📖 Описание доступных кнопок:\n"]
        all_buttons = await storage.get_buttons(only_active=False)
        for button in all_buttons:
            if await button_is_available(storage, button, user.name):
                clicks_left = await get_button_clicks(storage, button.name)
                remains = f" (Остаток: {clicks_left})" if clicks_left else ""
                output.append(f"🔘 {button.name}{remains}\n└ {button.specification or 'Нет описания'}")

        full_text = "\n\n".join(output)
        if len(full_text) > 4000:
            full_text = full_text[:3950] + "\n... (список слишком велик)"
        await api.messages.send(user_id=user.vk_id, message=full_text, random_id=0)
        return True

    if cmd == "set_multi":
        is_multi = bool(user.use_many_blocks)
        status_text = "включен 🟢" if is_multi else "выключен 🔴"
        toggle_label = "🔴 Выключить" if is_multi else "🟢 Включить"
        kb = get_vk_inline_kb([
            [(toggle_label, {"cmd": "toggle_multi"})],
            [("⬅️ Назад в настройки", {"cmd": "back_settings"})],
        ])
        await api.messages.send(
            user_id=user.vk_id,
            message=f"🏗 Режим выбора количества блоков сейчас {status_text}.\nЕсли включить, бот будет спрашивать количество перед выдачей.",
            random_id=0,
            keyboard=kb
        )
        return True

    if cmd == "toggle_multi":
        user.use_many_blocks = not bool(user.use_many_blocks)
        await storage.save_user(user)
        status = "включен" if user.use_many_blocks else "выключен"
        await api.messages.send(
            user_id=user.vk_id,
            message=f"✅ Режим «Много блоков» {status}.",
            random_id=0,
            keyboard=build_settings_kb()
        )
        return True

    if cmd == "set_name_menu":
        current_name = user.name or "Не установлено"
        kb = get_vk_inline_kb([
            [("📝 Ввести новое", {"cmd": "input_stat_name"}), ("🗑 Сбросить", {"cmd": "reset_stat_name"})],
            [("⬅️ Назад в настройки", {"cmd": "back_settings"})],
        ])
        await api.messages.send(
            user_id=user.vk_id,
            message=f"🏷 Сейчас ваше имя: {current_name}\n\nОно отображается в общей статистике. Если у вас несколько аккаунтов (ТГ и ВК), укажите одно имя — статистика объединится.",
            random_id=0,
            keyboard=kb
        )
        return True

    if cmd == "input_stat_name":
        vk_input_states[user.vk_id] = "stat_name"
        await api.messages.send(
            user_id=user.vk_id,
            message="✍️ Введите ваше новое имя (2–15 символов, буквы/цифры/пробелы).\nДля отмены напишите «Отмена».",
            random_id=0
        )
        return True

    if cmd == "reset_stat_name":
        if not user.vk_first_name or not user.vk_last_name:
            try:
                vk_profiles = await api.users.get(user_ids=[user.vk_id])
                if vk_profiles:
                    user.vk_first_name = vk_profiles[0].first_name
                    user.vk_last_name = vk_profiles[0].last_name
            except Exception:
                pass

        full_vk_name = f"{user.vk_first_name or ''} {user.vk_last_name or ''}".strip()
        user.name = full_vk_name or f"vk_{user.vk_id}"
        await storage.save_user(user)
        await log.write("VK Имя сброшено", user=str(user.vk_id))
        await api.messages.send(
            user_id=user.vk_id,
            message=f"🗑 Имя сброшено на {user.name}.",
            random_id=0,
            keyboard=build_settings_kb()
        )
        return True


    if cmd == "set_child_menu":
        current_child = user.child_name or "Не установлено"
        kb = get_vk_inline_kb([
            [("📝 Ввести новое", {"cmd": "input_child_name"}), ("🗑 Сбросить", {"cmd": "reset_child_name"})],
            [("⬅️ Назад в настройки", {"cmd": "back_settings"})],
        ])
        await api.messages.send(
            user_id=user.vk_id,
            message=f"👶 Сейчас имя ребенка: {current_child}\n\nИспользуется для персонализации сообщений, которые генерирует ИИ.",
            random_id=0,
            keyboard=kb
        )
        return True

    if cmd == "input_child_name":
        vk_input_states[user.vk_id] = "child_name"
        await api.messages.send(
            user_id=user.vk_id,
            message="✍️ Введите новое имя ребенка (2–15 символов, только буквы и пробелы).\nДля отмены напишите «Отмена».",
            random_id=0
        )
        return True

    if cmd == "reset_child_name":
        user.child_name = None
        await storage.save_user(user)
        await log.write("VK Имя ребенка сброшено", user=str(user.vk_id))
        await api.messages.send(
            user_id=user.vk_id,
            message="🗑 Имя ребенка сброшено.",
            random_id=0,
            keyboard=build_settings_kb()
        )
        return True

    if cmd == "back_settings":
        vk_input_states.pop(user.vk_id, None)
        await api.messages.send(
            user_id=user.vk_id,
            message="⚙️ Ваши настройки:",
            random_id=0,
            keyboard=build_settings_kb()
        )
        return True

    if cmd == "set_medals":
        raw_text = await format_medals_showcase(storage, user.id)
        await api.messages.send(
            user_id=user.vk_id,
            message=strip_html(raw_text),
            random_id=0
        )
        return True

    if cmd == "set_leaderboard":
        raw_text = await format_leaderboard(storage, user.id)
        await api.messages.send(
            user_id=user.vk_id,
            message=strip_html(raw_text),
            random_id=0
        )
        await log.write("VK Просмотр Топ-10 волонтеров", user=user.name or str(user.vk_id))
        return True

    if cmd == "set_balance":
        txs = await storage.get_user_transactions(user.id, limit=5)
        lines = [f"💰 Ваш баланс: {user.coins_balance} монет\n"]
        if txs:
            lines.append("📜 Последние операции:")
            for tx in txs:
                sign = "+" if tx.amount > 0 else ""
                lines.append(f"• {sign}{tx.amount} монет — {tx.description or tx.reason}")
        else:
            lines.append("Операций пока нет.")
        await api.messages.send(user_id=user.vk_id, message="\n".join(lines), random_id=0)
        return True

    if cmd == "start_donation":
        vk_input_states[user.vk_id] = "donation_amount"
        await api.messages.send(
            user_id=user.vk_id,
            message="💸 Введите сумму пожертвования в рублях (целым числом, например: 500).\nДля отмены напишите «Отмена».",
            random_id=0,
        )
        return True

    if cmd.startswith("don_ok:") or cmd.startswith("don_no:"):
        action, don_str = cmd.split(":")
        donation_id = int(don_str)
        from services.economy import EconomyService
        from utils.donation_notifications import notify_donor_decision
        eco = EconomyService(storage)
        try:
            if action == "don_ok":
                res = await eco.approve_donation(donation_id=donation_id, reviewer_user_id=user.id)
                msg = f"✅ Донат #{donation_id} подтвержден (+{res.coins_amount} монет)." if res.applied else "⚠️ Заявка уже обработана."
                await api.messages.send(user_id=user.vk_id, message=msg, random_id=0)
                if res.applied:
                    await notify_donor_decision(storage, res.user_id, donation_id, approved=True, new_balance=res.new_balance)
            else:
                res = await eco.reject_donation(donation_id=donation_id, reviewer_user_id=user.id)
                msg = f"❌ Донат #{donation_id} отклонен." if res.applied else "⚠️ Заявка уже обработана."
                await api.messages.send(user_id=user.vk_id, message=msg, random_id=0)
                if res.applied:
                    await notify_donor_decision(storage, res.user_id, donation_id, approved=False)
        except (PermissionError, ValueError) as e:
            await api.messages.send(user_id=user.vk_id, message=f"⚠️ {e}", random_id=0)
        return True



    return False


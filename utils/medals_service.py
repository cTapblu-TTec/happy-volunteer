import datetime
import logging
from collections import defaultdict
from typing import Optional

from pytz import timezone

from config.config import bot, settings
from database.models import Medal, User
from database.storage import StorageProtocol
from utils.bot_utils import safe_tg_send
from utils.log import log
from utils.messenger import send_to_user

logger = logging.getLogger(__name__)
MSK = timezone("Europe/Moscow")

DEFAULT_MEDALS = [
    # Ежедневные
    Medal(code="daily_top_1", name="🥇 Лидер дня", category="daily", threshold=1,
          description="1-е место по количеству кликов за сутки"),
    Medal(code="daily_top_2", name="🥈 Серебро дня", category="daily", threshold=2,
          description="2-е место по количеству кликов за сутки"),
    Medal(code="daily_top_3", name="🥉 Бронза дня", category="daily", threshold=3,
          description="3-е место по количеству кликов за сутки"),
    Medal(code="daily_sprinter", name="⚡ Спринтер дня", category="daily", threshold=50,
          description="От 50 и более кликов за один день"),
    Medal(code="daily_allrounder", name="🎯 Универсал дня", category="daily", threshold=3,
          description="Работа по 3 и более разным кнопкам за сутки"),

    # Еженедельные
    Medal(code="weekly_hero", name="👑 Герой недели", category="weekly", threshold=1,
          description="1-е место по сумме кликов за прошедшую неделю"),
    Medal(code="weekly_marathon", name="🔥 Недельный марафон", category="weekly", threshold=5,
          description="Активность 5 и более дней за прошедшую неделю"),

    # Достижения (разовые)
    Medal(code="first_step", name="🌱 Первый шаг", category="achievement", threshold=1,
          description="Самый первый выполненный блок в боте"),
    Medal(code="clicks_100", name="🚀 Втянулся", category="achievement", threshold=100,
          description="100 выполненных блоков за всё время"),
    Medal(code="clicks_1000", name="💪 Профи", category="achievement", threshold=1000,
          description="1 000 выполненных блоков за всё время"),
    Medal(code="clicks_10000", name="🦁 Легенда", category="achievement", threshold=10000,
          description="10 000 выполненных блоков за всё время"),
    Medal(code="days_7", name="📆 Неделя в строю", category="achievement", threshold=7,
          description="7 активных дней помощи"),
    Medal(code="days_30", name="🏅 Верность делу", category="achievement", threshold=30,
          description="30 активных дней помощи"),
    Medal(code="night_watch", name="🌙 Ночной дозор", category="achievement", threshold=None,
          description="Выдача блока глубокой ночью (с 00:00 до 05:00 МСК)"),
    Medal(code="bulk_master", name="🏗 Оптовик", category="achievement", threshold=10,
          description="Выдача максимума (Х10 блоков) за одно нажатие"),
]


RANK_LADDER: list[tuple[int, str]] = [
    (100, "🌟 Легенда фонда"),
    (50, "🎖 Ветеран помощи"),
    (25, "🛡 Наставник"),
    (10, "⭐ Опытный волонтер"),
    (3, "🌿 Активист"),
    (1, "🌱 Новичок"),
]

STANDARD_RANKS = {title for _, title in RANK_LADDER}

async def check_and_update_rank(storage: StorageProtocol, user: User, vk_api=None) -> Optional[str]:
    """Проверяет общее число медалей и при достижении порога повышает user.rank."""
    if user.rank and user.rank not in STANDARD_RANKS:
        # Кастомное звание, заданное админом вручную, не перезаписываем
        return None

    user_medals = await storage.get_user_medals(user.id)
    total_medals = len(user_medals)

    new_rank = None
    for min_medals, title in RANK_LADDER:
        if total_medals >= min_medals:
            new_rank = title
            break

    if new_rank and new_rank != user.rank:
        old_rank = user.rank or "Без звания"
        user.rank = new_rank
        await storage.save_user(user)
        await log.write(
            f"🎖 Повышение звания: {user.name} ({old_rank} -> {new_rank}, медалей: {total_medals})",
            user="system"
        )
        # Отправляем поздравление только начиная со 2-го звания (чтобы при 1-й медали не дублировать "Первый шаг")
        if total_medals >= 3:
            text = f"🎖 <b>Повышение звания!</b>\nВаше новое звание: <b>{new_rank}</b> (за {total_medals} наград)"
            await send_to_user(user=user, text=text, vk_api=vk_api)
        return new_rank

    return None


async def ensure_default_medals(storage: StorageProtocol) -> None:
    """Создает стартовые медали в БД, если их еще нет."""
    existing = {m.code for m in await storage.get_all_medals(only_active=False)}
    created_cnt = 0
    for item in DEFAULT_MEDALS:
        if item.code not in existing:
            await storage.create_medal(item)
            created_cnt += 1
    if created_cnt:
        logger.info(f"Добавлено {created_cnt} стартовых медалей в БД.")


async def _grant_medal(
    storage: StorageProtocol, user: User, medal: Medal, comment: str, vk_api=None, once: bool = False
) -> bool:
    """Выдает медаль пользователю, обновляет счетчик и отправляет поздравление."""
    if not medal or not medal.active:
        return False
    if once and await storage.has_medal(user.id, medal.id):
        return False

    await storage.award_medal(user.id, medal.id, comment=comment)
    await storage.update_total_stat(user.id, motive="Награды", add_clicks=0, add_medals=1)

    text = f"🎉 <b>Новая награда!</b>\nВы получили медаль: <b>{medal.name}</b>\n<i>{comment}</i>"
    await send_to_user(user=user, text=text, vk_api=vk_api)
    await log.write(f"🏅 Медаль '{medal.name}' -> {user.name} ({comment})", user="system")

    await check_and_update_rank(storage, user, vk_api=vk_api)
    return True


async def process_click_achievements(
    storage: StorageProtocol, user: User, motive: str, blocks: int, vk_api=None
) -> None:
    """Обновляет общую статистику и проверяет мгновенные достижения после нажатия."""
    await storage.update_total_stat(user.id, motive=motive or "None", add_clicks=blocks)
    total_clicks, days_active = await storage.get_user_totals(user.id)

    checks = [
        ("first_step", total_clicks >= 1, "Первый выполненный блок!"),
        ("clicks_100", total_clicks >= 100, f"Достигнуто {total_clicks} блоков"),
        ("clicks_1000", total_clicks >= 1000, f"Достигнуто {total_clicks} блоков"),
        ("clicks_10000", total_clicks >= 10000, f"Достигнуто {total_clicks} блоков"),
        ("days_7", days_active >= 7, f"{days_active} активных дней"),
        ("days_30", days_active >= 30, f"{days_active} активных дней"),
        ("bulk_master", blocks >= 10, "Выдача Х10 блоков за один раз"),
    ]

    now_msk = datetime.datetime.now(MSK)
    if 0 <= now_msk.hour < 5:
        checks.append(("night_watch", True, f"Работа в ночную смену ({now_msk.strftime('%H:%M')} МСК)"))

    for code, condition, comment in checks:
        if condition:
            medal = await storage.get_medal(code)
            if medal:
                # Учитываем кастомный порог из SQLAdmin, если админ его поменял
                if medal.threshold and code.startswith("clicks_") and total_clicks < medal.threshold:
                    continue
                if medal.threshold and code.startswith("days_") and days_active < medal.threshold:
                    continue
                await _grant_medal(storage, user, medal, comment, vk_api=vk_api, once=True)
async def award_daily_medals(storage: StorageProtocol, vk_api=None) -> None:
    """Подведение итогов суток перед сбросом DayStatistic."""
    records = await storage.get_day_stat(only_statistical=True)
    if not records:
        return

    user_clicks: dict[int, int] = defaultdict(int)
    user_buttons: dict[int, set[str]] = defaultdict(set)
    for r in records:
        user_clicks[r.user_id] += r.clicks
        user_buttons[r.user_id].add(r.button_name)

    ranked = sorted(user_clicks.items(), key=lambda x: x[1], reverse=True)
    date_label = datetime.datetime.now(MSK).strftime("%d.%m.%Y")
    digest_lines = [f"🏆 <b>Итоги дня ({date_label}):</b>\n"]

    # 1. Топ-3 дня
    top_codes = ["daily_top_1", "daily_top_2", "daily_top_3"]
    for idx, (uid, clicks) in enumerate(ranked[:3]):
        user = await storage.get_user(pk=uid)
        medal = await storage.get_medal(top_codes[idx])
        if user and medal and clicks > 0:
            await _grant_medal(storage, user, medal, f"{clicks} кл. за {date_label}", vk_api=vk_api)
            digest_lines.append(f"{medal.name}: <b>{user.name}</b> ({clicks})")

    # 2. Спринтер и Универсал дня
    sprinter = await storage.get_medal("daily_sprinter")
    allrounder = await storage.get_medal("daily_allrounder")

    for uid, clicks in ranked:
        user = await storage.get_user(pk=uid)
        if not user:
            continue
        if sprinter and sprinter.active and clicks >= (sprinter.threshold or 50):
            await _grant_medal(storage, user, sprinter, f"{clicks} кл. за {date_label}", vk_api=vk_api)
        if allrounder and allrounder.active and len(user_buttons[uid]) >= (allrounder.threshold or 3):
            cnt_b = len(user_buttons[uid])
            await _grant_medal(storage, user, allrounder, f"{cnt_b} разных кнопок за {date_label}", vk_api=vk_api)

    if len(digest_lines) > 1 and bot:
        await safe_tg_send(bot.send_message(settings.ADMIN_LOG_CHAT, "\n".join(digest_lines), parse_mode="HTML"))


async def award_weekly_medals(storage: StorageProtocol, vk_api=None) -> None:
    """Еженедельное награждение (запускается по понедельникам)."""
    since = datetime.datetime.now() - datetime.timedelta(days=7)
    weekly_rows = await storage.get_weekly_top(since)
    if not weekly_rows:
        return

    # Сортируем по количеству активных дней с наградами за неделю
    weekly_rows.sort(key=lambda x: x[1], reverse=True)
    week_label = datetime.datetime.now(MSK).strftime("%d.%m.%Y")

    hero = await storage.get_medal("weekly_hero")
    if hero and hero.active and weekly_rows:
        top_uid, active_days, _ = weekly_rows[0]
        top_user = await storage.get_user(pk=top_uid)
        if top_user:
            await _grant_medal(storage, top_user, hero, f"Лидер недели до {week_label}", vk_api=vk_api)

    marathon = await storage.get_medal("weekly_marathon")
    if marathon and marathon.active:
        min_days = marathon.threshold or 5
        for uid, active_days, _ in weekly_rows:
            if active_days >= min_days:
                u = await storage.get_user(pk=uid)
                if u:
                    await _grant_medal(
                        storage, u, marathon, f"{active_days} активных дн. за неделю до {week_label}", vk_api=vk_api
                    )

async def format_medals_showcase(storage: StorageProtocol, user_id: int) -> str:
    """Формирует витрину всех наград волонтера (открытые + прогресс по закрытым + история)."""
    all_medals = await storage.get_all_medals(only_active=True)
    user_medals = await storage.get_user_medals(user_id)
    total_clicks, days_active = await storage.get_user_totals(user_id)

    earned_counts: dict[int, int] = defaultdict(int)
    for um in user_medals:
        earned_counts[um.medal_id] += 1

    user = await storage.get_user(pk=user_id)
    current_rank = (user.rank if user and user.rank else "🌱 Новичок")
    medals_cnt = len(user_medals)

    next_rank_info = ""
    for min_medals, title in reversed(RANK_LADDER):
        if medals_cnt < min_medals:
            next_rank_info = f" (до «{title}»: еще {min_medals - medals_cnt} мед.)"
            break

    lines = [
        f"🏅 <b>Витрина наград и достижений</b>",
        f"🎖 Звание: <b>{current_rank}</b>{next_rank_info}",
        f"📊 Медалей: <b>{medals_cnt}</b> | Блоков: <b>{total_clicks}</b> | Активных дней: <b>{days_active}</b>\n"
    ]

    sections = [
        ("📅 <b>Ежедневные награды</b> (многоразовые):", "daily"),
        ("🗓 <b>Еженедельные награды</b> (многоразовые):", "weekly"),
        ("🏆 <b>Достижения:</b>", "achievement"),
    ]

    for title, cat in sections:
        cat_medals = [m for m in all_medals if m.category == cat]
        if not cat_medals:
            continue
        lines.append(title)
        for m in cat_medals:
            cnt = earned_counts.get(m.id, 0)
            if cat in ("daily", "weekly"):
                badge = f" (получено: <b>{cnt}</b>)" if cnt > 0 else " (пока 0)"
                lines.append(f"• {m.name}{badge} — <i>{m.description}</i>")
            else:
                if cnt > 0:
                    lines.append(f"✅ <b>{m.name}</b> — <i>{m.description}</i>")
                else:
                    progress = ""
                    if m.code.startswith("clicks_") and m.threshold:
                        progress = f" [{min(total_clicks, m.threshold)}/{m.threshold}]"
                    elif m.code.startswith("days_") and m.threshold:
                        progress = f" [{min(days_active, m.threshold)}/{m.threshold}]"
                    lines.append(f"🔒 {m.name}{progress} — <i>{m.description}</i>")
        lines.append("")

    if user_medals:
        lines.append("🕒 <b>Последние 5 наград:</b>")
        for um in user_medals[:5]:
            dt = um.awarded_at.strftime("%d.%m.%Y") if um.awarded_at else ""
            m_name = um.medal.name if um.medal else "Медаль"
            comm = f" — <i>{um.comment}</i>" if um.comment else ""
            lines.append(f"• {dt}: <b>{m_name}</b>{comm}")

    return "\n".join(lines).strip()


async def format_leaderboard(storage: StorageProtocol, current_user_id: int) -> str:
    """Формирует Топ-10 волонтеров за сегодня и за всё время + позицию текущего юзера."""
    place_icons = {1: "🥇", 2: "🥈", 3: "🥉"}
    lines = ["🏆 <b>Рейтинг волонтеров (Топ-10)</b>\n"]

    # --- 1. ТОП-10 ЗА СЕГОДНЯ (по кликам) ---
    day_records = await storage.get_day_stat(only_statistical=True)
    day_clicks: dict[int, int] = defaultdict(int)
    for r in day_records:
        day_clicks[r.user_id] += r.clicks

    day_ranked = sorted(day_clicks.items(), key=lambda x: x[1], reverse=True)
    lines.append("📅 <b>Лидеры сегодня (по блокам):</b>")
    if not day_ranked:
        lines.append("<i>Сегодня пока нет активности — станьте первым!</i>")
    else:
        for idx, (uid, clicks) in enumerate(day_ranked[:10], 1):
            u = await storage.get_user(pk=uid)
            if not u:
                continue
            prefix = place_icons.get(idx, f"{idx}.")
            me_mark = " 👈 <b>Вы</b>" if uid == current_user_id else ""
            lines.append(f"{prefix} <b>{u.name}</b> — {clicks} бл.{me_mark}")

        my_day_pos = next((i for i, (uid, _) in enumerate(day_ranked, 1) if uid == current_user_id), None)
        if my_day_pos and my_day_pos > 10:
            lines.append(f"...\n📍 Ваше место сегодня: <b>{my_day_pos}-е</b> ({day_clicks[current_user_id]} бл.)")

    lines.append("")

    # --- 2. ТОП-10 ЗА ВСЁ ВРЕМЯ (по медалям, при равенстве — по блокам) ---
    all_time = await storage.get_all_time_leaderboard()
    active_all_time = [row for row in all_time if row[1] > 0 or row[2] > 0]
    active_all_time.sort(key=lambda x: (x[2], x[1]), reverse=True)

    lines.append("🌟 <b>Зал славы (за всё время):</b>")
    if not active_all_time:
        lines.append("<i>Зал славы пока пуст.</i>")
    else:
        for idx, (uid, clicks, medals_cnt) in enumerate(active_all_time[:10], 1):
            u = await storage.get_user(pk=uid)
            if not u:
                continue
            prefix = place_icons.get(idx, f"{idx}.")
            rank_str = f" [{u.rank}]" if u.rank else ""
            me_mark = " 👈 <b>Вы</b>" if uid == current_user_id else ""
            lines.append(f"{prefix} <b>{u.name}</b>{rank_str} — 🏅 {medals_cnt} | 📦 {clicks}{me_mark}")

        my_all_pos = next((i for i, (uid, _, _) in enumerate(active_all_time, 1) if uid == current_user_id), None)
        if my_all_pos and my_all_pos > 10:
            my_row = active_all_time[my_all_pos - 1]
            lines.append(f"...\n📍 Ваше место в зале славы: <b>{my_all_pos}-е</b> (🏅 {my_row[2]} | 📦 {my_row[1]})")

    return "\n".join(lines).strip()

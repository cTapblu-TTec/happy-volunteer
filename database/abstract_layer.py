import logging

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

import database.db_adm_chats as adm_chats
import database.db_buttons as buttons
import database.db_files as files
import database.db_files_id as files_id
import database.db_gr_vs_btn as gr_vs_btn
import database.db_groups as groups
import database.db_guests as guests
import database.db_moderators as moderators
import database.db_statistic as statistic
import database.db_users as users
from database.models import User, DayStatistic, AdmChat, Moderator, Guest, Button, File, Base, Group
from database import db_medals as medals
from database import db_economy as economy
from database import db_world as world

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, engine: AsyncEngine):
        self.engine = engine
        self.async_session = async_sessionmaker(self.engine, expire_on_commit=False)

    # --- session передается ПЕРВЫМ аргументом ---
    async def _safe_execute(self, func, *args, **kwargs):
        async with self.async_session() as session:
            try:
                # Передаем session в начало
                result = await func(session, *args, **kwargs)
                await session.commit()
                return result
            except Exception as e:
                await session.rollback()
                logger.error(f"Ошибка в {func.__name__}: {e}")
                raise

    # ----==== USERS ====----
    async def add_user(self, new_user: User):
        return await self._safe_execute(users.add_new, new_user)

    async def del_user(self, del_user: User):
        return await self._safe_execute(users.delete, del_user)

    async def get_user(self, attr, attr_name: str = 'id'):
        async with self.async_session() as session:
            return await users.get(session, attr, attr_name)  # Поправил порядок

    async def all_users(self):
        async with self.async_session() as session:
            return await users.get_all(session)

    async def all_deleted_users(self):
        async with self.async_session() as session:
            return await users.get_deleted(session)

    # ----==== BUTTONS ====----
    async def all_buttons(self, only_active: bool = True):
        async with self.async_session() as session:
            return await buttons.get_all(session, only_active=only_active)

    async def add_button(self, new_button: Button) -> bool:
        return await self._safe_execute(buttons.add, new_button)

    async def get_button(self, button_id: int) -> Button | None:
        async with self.async_session() as session:
            return await buttons.get(session, button_id)  # Поправил порядок

    async def set_button_value(self, button: int | str, attr_name: str, attr_value) -> bool:
        return await self._safe_execute(buttons.set_value, button, attr_name, attr_value)

    async def del_button(self, butt_name: str) -> bool:
        return await self._safe_execute(buttons.delete_btn, butt_name)

    # ----==== GROUPS ====----
    async def all_groups(self):
        async with self.async_session() as session:
            return await groups.get_all(session)

    async def set_group_value(self, group: int | str, attr_name: str, attr_value) -> bool:
        return await self._safe_execute(groups.set_value, group, attr_name, attr_value)

    async def add_group(self, new_group: Group) -> bool:
        return await self._safe_execute(groups.add, new_group)

    # ----==== GROUPS VS BUTTONS ====----
    async def set_button_group(self, btn_id: int, gr_id: int) -> bool:
        return await self._safe_execute(gr_vs_btn.set_value, btn_id, gr_id)

    # ----==== FILES ====----
    async def all_files(self):
        async with self.async_session() as session:
            return await files.get_all(session)

    async def ubd_file(self, file):
        return await self._safe_execute(files.ubd_file, file)

    async def get_file(self, file):
        async with self.async_session() as session:
            return await files.get_file(session, file)  # Поправил порядок

    async def del_file(self, file_name: str) -> bool:
        return await self._safe_execute(files.delete_file, file_name)

    # ----==== TG_FILES_ID ====----
    async def add_file_id(self, file_id):
        return await self._safe_execute(files_id.add_file, file_id)

    async def get_file_tg(self, file_id):
        async with self.async_session() as session:
            return await files_id.get_file(session, file_id)  # Поправил порядок

    async def get_file_tg_by_name(self, file_name: str):
        async with self.async_session() as session:
            file = await files.get_file(session, file_name)  # Поправил порядок
            if not file: return None
            return await files_id.get_file(session, file.id_in_tg_id)

    # ----==== GUESTS ====----
    async def add_guest(self, new_user: Guest):
        return await self._safe_execute(guests.add_new, new_user)

    async def all_guests(self):
        async with self.async_session() as session:
            return await guests.get_all(session)

    async def del_guest(self, guest_id: int):
        return await self._safe_execute(guests.delete, guest_id)

    async def get_guest(self, attr, attr_name: str = 'id') -> Guest | None:
        async with self.async_session() as session:
            return await guests.get(session, attr, attr_name)  # Поправил порядок

    # ----==== ADM_CHATS ====----
    async def adm_chat_upd(self, chat_id: int, attr: str, value):
        return await self._safe_execute(adm_chats.update, chat_id, attr, value)

    async def adm_chat_upd_dict(self, chat_id: int, dict_attr: dict):
        return await self._safe_execute(adm_chats.update_dict, chat_id, dict_attr)

    async def adm_chat_write(self, chat: AdmChat):
        return await self._safe_execute(adm_chats.write_chat, chat)

    async def all_adm_chats(self):
        async with self.async_session() as session:
            return await adm_chats.get_all(session)

    async def get_adm_chat(self, chat_id) -> AdmChat:
        async with self.async_session() as session:
            return await adm_chats.get(session, chat_id)

    # ----==== MODERATORS ====----
    async def id_all_moderators(self) -> list[str] | None:
        async with self.async_session() as session:
            return await moderators.get_id_all(session)

    async def all_moderators(self) -> list[Moderator] | None:
        async with self.async_session() as session:
            return await moderators.get_all(session)

    async def get_moderator(self, moder_id: int) -> Moderator | None:
        async with self.async_session() as session:
            return await moderators.get(session, moder_id)

    async def add_moderator(self, user_id: int) -> bool:
        return await self._safe_execute(moderators.add_new, user_id)

    async def list_tg_id_moders(self) -> list:
        async with self.async_session() as session:
            return await moderators.list_tg_id(session)

    async def set_moderator_value(self, moder_id: int, attr_name: str, attr_value: bool) -> bool:
        return await self._safe_execute(moderators.set_value, moder_id, attr_name, attr_value)

    # ----==== STATISTIC ====----
    async def write_stat(self, event: DayStatistic):
        return await self._safe_execute(statistic.new_event, event)

    async def clear_day_stat(self):
        return await self._safe_execute(statistic.clear_all)

    async def get_day_stat(self, only_statistical: bool):
        async with self.async_session() as session:
            return await statistic.get_all(session, only_statistical)

    async def get_day_stat_user(self, user_id):
        async with self.async_session() as session:
            return await statistic.get_user(session, user_id)

    async def get_total_stat(self, limit: int = 50):
        """Получить глобальную статистику (TotalStatistic) с предзагрузкой пользователей."""
        async with self.async_session() as session:
            # Вызываем функцию из вашего модуля database/db_statistic.py
            return await statistic.get_total_statistics(session, limit)

    # ----==== WRITE BUFFER ====----
    async def write_bufer(self, usrs: dict[str, User], btns: dict[str, Button], fls: dict[str, File]):
        async with self.async_session() as session:
            try:
                if usrs: await users.wr_buf(session, usrs)
                if btns: await buttons.wr_buf(session, btns)
                if fls:  await files.wr_buf(session, fls)
                await session.commit()
            except Exception as e:
                await session.rollback()
                logger.error(f"Ошибка буфера: {e}")
                raise

    async def drop_and_create(self):
        """Удаляет все таблицы и создает их заново."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        logger.info("База данных пересоздана.")

    # ----==== МЕДАЛИ ====----

    async def all_medals(self, only_active: bool = False):
        async with self.async_session() as session:
            return await medals.get_all_medals(session, only_active)

    async def get_medal_by_code(self, code: str):
        async with self.async_session() as session:
            return await medals.get_medal_by_code(session, code)

    async def add_medal(self, medal):
        async with self.async_session() as session:
            async with session.begin():
                return await medals.add_medal(session, medal)

    async def award_medal(self, user_id: int, medal_id: int, comment: str | None = None):
        async with self.async_session() as session:
            async with session.begin():
                return await medals.award_user_medal(session, user_id, medal_id, comment)

    async def has_medal(self, user_id: int, medal_id: int) -> bool:
        async with self.async_session() as session:
            return await medals.has_user_medal(session, user_id, medal_id)

    async def get_user_medals(self, user_id: int):
        async with self.async_session() as session:
            return await medals.get_user_medals(session, user_id)

    async def upsert_total_stat(self, user_id: int, motive: str, add_clicks: int, add_medals: int = 0):
        async with self.async_session() as session:
            async with session.begin():
                return await medals.upsert_total_stat(session, user_id, motive, add_clicks, add_medals)

    async def get_user_totals_summary(self, user_id: int):
        async with self.async_session() as session:
            return await medals.get_user_totals_summary(session, user_id)

    async def get_all_time_leaderboard(self):
        async with self.async_session() as session:
            return await medals.get_all_time_leaderboard(session)


    # ----==== ECONOMY & ORGANIZATIONS ====----
    async def get_organization(self, org_id: int):
        async with self.async_session() as session:
            return await economy.get_organization(session, org_id)

    async def get_organization_by_vk_group(self, vk_group_id: int):
        async with self.async_session() as session:
            return await economy.get_organization_by_vk_group(session, vk_group_id)

    async def change_user_coins(
        self,
        *,
        user_id: int,
        org_id: int,
        amount: int,
        reason: str,
        description: str | None = None,
        idempotency_key: str | None = None,
    ) -> tuple[int, bool]:
        async with self.async_session() as session:
            async with session.begin():
                return await economy.change_user_coins(
                    session,
                    user_id=user_id,
                    org_id=org_id,
                    amount=amount,
                    reason=reason,
                    description=description,
                    idempotency_key=idempotency_key,
                )

    async def record_social_action_and_reward(
        self,
        *,
        org_id: int,
        user_id: int,
        vk_group_id: int,
        vk_post_id: int,
        action_type: str,
        coins_awarded: int,
    ) -> int | None:
        async with self.async_session() as session:
            async with session.begin():
                return await economy.record_social_action_and_reward(
                    session,
                    org_id=org_id,
                    user_id=user_id,
                    vk_group_id=vk_group_id,
                    vk_post_id=vk_post_id,
                    action_type=action_type,
                    coins_awarded=coins_awarded,
                )

    async def create_donation(self, donation):
        async with self.async_session() as session:
            async with session.begin():
                return await economy.create_donation(session, donation)

    async def approve_donation(self, donation_id: int, reviewer_user_id: int):
        """Атомарно переводит заявку в approved и начисляет монеты донору в одной транзакции."""
        import datetime
        async with self.async_session() as session:
            async with session.begin():
                donation = await economy.get_donation(session, donation_id, for_update=True)
                if not donation:
                    raise ValueError(f"Донат #{donation_id} не найден")
                if donation.status != "pending":
                    return donation, None, False  # Уже обработан другим казначеем

                donation.status = "approved"
                donation.reviewed_by_user_id = reviewer_user_id
                donation.reviewed_at = datetime.datetime.now()

                new_balance, _ = await economy.change_user_coins(
                    session,
                    user_id=donation.user_id,
                    org_id=donation.org_id,
                    amount=donation.coins_amount,
                    reason="donation",
                    description=f"Донат #{donation.id} ({donation.amount_rub} руб.)",
                    idempotency_key=f"donation:{donation.id}",
                )
                return donation, new_balance, True

    async def reject_donation(self, donation_id: int, reviewer_user_id: int, reason: str | None = None):
        import datetime
        async with self.async_session() as session:
            async with session.begin():
                donation = await economy.get_donation(session, donation_id, for_update=True)
                if not donation:
                    raise ValueError(f"Донат #{donation_id} не найден")
                if donation.status != "pending":
                    return donation, False

                donation.status = "rejected"
                donation.reviewed_by_user_id = reviewer_user_id
                donation.reject_reason = reason
                donation.reviewed_at = datetime.datetime.now()
                return donation, True

    async def get_donation(self, donation_id: int):
        async with self.async_session() as session:
            return await economy.get_donation(session, donation_id)

    async def get_pending_donations(self, org_id: int):
        async with self.async_session() as session:
            return await economy.get_pending_donations(session, org_id)

    async def get_user_transactions(self, user_id: int, limit: int = 20):
        async with self.async_session() as session:
            return await economy.get_user_transactions(session, user_id, limit)

    async def get_active_vk_organizations(self):
        async with self.async_session() as session:
            return await economy.get_active_vk_organizations(session)


    # ----==== 2D WORLD ====----
    async def get_or_create_player_world_profile(self, user_id: int, org_id: int):
        async with self.async_session() as session:
            async with session.begin():
                return await world.get_or_create_player_world_profile(session, user_id, org_id)

    async def get_org_world_snapshot(self, org_id: int):
        async with self.async_session() as session:
            return await world.get_org_world_snapshot(session, org_id)

    async def update_player_position(self, user_id: int, x: int, y: int) -> None:
        async with self.async_session() as session:
            async with session.begin():
                await world.update_player_position(session, user_id, x, y)

    async def add_wall_post(self, plot_id: int, author_user_id: int, text: str):
        async with self.async_session() as session:
            async with session.begin():
                return await world.add_wall_post(session, plot_id, author_user_id, text)

    async def get_plot_wall_posts(self, plot_id: int, limit: int = 30):
        async with self.async_session() as session:
            return await world.get_plot_wall_posts(session, plot_id, limit)


# Инициализация
async def create_db(engine: AsyncEngine) -> Database:
    return Database(engine)

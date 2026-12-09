import logging
from typing import Optional, List, Dict, Any, Protocol, runtime_checkable
from transliterate import translit

from database.abstract_layer import Database
from database.bdb_send_buffer import SendBuffer
from database.models import (
    User, Button, File, Group, Guest,
    DayStatistic, TotalStatistic, AdmChat, Moderator, TgFileId, Medal, UserMedal, Organization, Donation,
    CoinTransaction
)

logger = logging.getLogger(__name__)


@runtime_checkable
class StorageProtocol(Protocol):
    """Единый контракт для TG, VK, SQLAdmin и утилит."""
    async def reload_cache(self) -> None: ...
    async def shutdown(self) -> None: ...

    async def get_user(self, *, pk: int = None, tg_id: int = None, vk_id: int = None) -> Optional[User]: ...
    async def get_all_users(self, include_deleted: bool = False) -> List[User]: ...
    async def save_user(self, user: User, immediate: bool = False) -> User: ...
    async def batch_save_users(self, users: List[User]) -> None: ...
    async def delete_user(self, user: User) -> None: ...

    async def get_button(self, name: str) -> Optional[Button]: ...
    async def get_button_by_id(self, button_id: int) -> Optional[Button]: ...
    async def get_buttons(self, only_active: bool = True) -> List[Button]: ...
    async def save_button(self, button: Button, immediate: bool = False) -> None: ...
    async def batch_save_buttons(self, buttons: List[Button]) -> None: ...
    async def set_button_value(self, btn_name: str, attr: str, val: Any) -> bool: ...
    async def delete_button(self, name: str) -> None: ...
    async def set_button_group(self, btn_id: int, gr_id: int) -> None: ...

    async def get_group(self, *, name: str = None, en_name: str = None) -> Optional[Group]: ...
    async def get_all_groups(self) -> List[Group]: ...
    async def save_group(self, group: Group) -> None: ...
    async def set_group_value(self, gr_name: str, attr: str, val: Any) -> bool: ...

    async def get_file(self, name: str) -> Optional[File]: ...
    async def get_all_files(self) -> List[File]: ...
    async def save_file(self, file: File, immediate: bool = False) -> None: ...
    async def delete_file(self, name: str) -> None: ...
    def invalidate_file_cache(self, file_name: Optional[str] = None) -> None: ...
    async def get_tg_file_id(self, file_name: str) -> Optional[TgFileId]: ...
    async def add_tg_file_id(self, file_id_obj: TgFileId) -> int: ...

    async def get_guest(self, *, pk: int = None, tg_id: int = None, vk_id: int = None) -> Optional[Guest]: ...
    async def get_all_guests(self) -> List[Guest]: ...
    async def add_guest(self, guest: Guest) -> None: ...
    async def delete_guest(self, guest_id: int) -> None: ...
    async def approve_guest(self, guest_id: int) -> Optional[User]: ...

    def is_moderator(self, tg_id: int) -> bool: ...
    def get_moderator_tg_ids(self) -> set[int]: ...
    async def get_moderator(self, user_pk: int) -> Optional[Moderator]: ...

    async def get_all_moderators(self) -> List[Moderator]: ...
    async def add_moderator(self, user_pk: int) -> None: ...
    async def update_moderator(self, user_pk: int, attr: str, value: bool) -> None: ...

    async def write_stat(self, event: DayStatistic) -> None: ...
    async def get_day_stat(self, only_statistical: bool = True) -> List[DayStatistic]: ...
    async def get_user_day_stat(self, user_pk: int) -> List[DayStatistic]: ...
    async def clear_day_stat(self) -> None: ...
    async def get_total_stat(self, limit: int = 50) -> List[TotalStatistic]: ...

    async def get_adm_chat(self, chat_id: int) -> Optional[AdmChat]: ...
    async def get_all_adm_chats(self) -> List[AdmChat]: ...
    async def save_adm_chat(self, chat: AdmChat) -> None: ...
    async def update_adm_chat(self, chat_id: int, values: Dict[str, Any]) -> None: ...

    # Медали
    async def get_all_medals(self, only_active: bool = True) -> List[Medal]: ...
    async def get_medal(self, code: str) -> Optional[Medal]: ...
    async def create_medal(self, medal: Medal) -> Medal: ...
    async def award_medal(self, user_id: int, medal_id: int, comment: Optional[str] = None) -> None: ...
    async def has_medal(self, user_id: int, medal_id: int) -> bool: ...
    async def get_user_medals(self, user_id: int) -> List[UserMedal]: ...
    async def update_total_stat(self, user_id: int, motive: str, add_clicks: int, add_medals: int = 0) -> None: ...
    async def get_user_totals(self, user_id: int) -> tuple[int, int]: ...
    async def get_all_time_leaderboard(self) -> List[tuple[int, int, int]]: ...

    # экономика:
    async def get_organization(self, org_id: int) -> Optional[Organization]: ...
    async def get_organization_by_vk_group(self, vk_group_id: int) -> Optional[Organization]: ...
    async def change_user_coins(
        self, *, user_id: int, org_id: int, amount: int, reason: str,
        description: Optional[str] = None, idempotency_key: Optional[str] = None
    ) -> tuple[int, bool]: ...
    async def record_social_action(
        self, *, org_id: int, user_id: int, vk_group_id: int, vk_post_id: int,
        action_type: str, coins_awarded: int
    ) -> Optional[int]: ...
    async def create_donation(self, donation: Donation) -> Donation: ...
    async def approve_donation(self, donation_id: int, reviewer_user_id: int) -> tuple[Donation, Optional[int], bool]: ...
    async def reject_donation(self, donation_id: int, reviewer_user_id: int, reason: Optional[str] = None) -> tuple[Donation, bool]: ...
    async def get_donation(self, donation_id: int) -> Optional[Donation]: ...
    async def get_pending_donations(self, org_id: int) -> List[Donation]: ...
    async def get_user_transactions(self, user_id: int, limit: int = 20) -> List[CoinTransaction]: ...
    async def get_active_vk_organizations(self) -> List[Organization]: ...


    # 2д мир:
    async def get_or_create_player_world_profile(self, user_id: int, org_id: int) -> tuple[Any, Any]: ...
    async def get_org_world_snapshot(self, org_id: int) -> tuple[list[Any], list[Any]]: ...
    async def update_player_position(self, user_id: int, x: int, y: int) -> None: ...
    async def add_wall_post(self, plot_id: int, author_user_id: int, text: str) -> Any: ...
    async def get_plot_wall_posts(self, plot_id: int, limit: int = 30) -> list[Any]: ...


class BotStorage:
    """Единый слой доступа к данным (Read-Through + Write-Behind/Write-Through)."""

    def __init__(self, db: Database, file_cache_dict: Optional[Dict[str, Any]] = None):
        self._db = db
        self._buffer = SendBuffer(db)
        self._external_file_cache = file_cache_dict if file_cache_dict is not None else {}

        self._users_by_pk: Dict[int, User] = {}
        self._users_by_tg: Dict[int, User] = {}
        self._users_by_vk: Dict[int, User] = {}

        self._buttons: Dict[str, Button] = {}
        self._groups: Dict[str, Group] = {}
        self._en_groups: Dict[str, str] = {}
        self._files: Dict[str, File] = {}
        self._moderators_tg: set[int] = set()

        self._medals: Dict[str, Medal] = {}
    async def reload_cache(self) -> None:
        """Полная перезагрузка RAM из PostgreSQL и сброс файлового кэша."""
        logger.info("Синхронизация BotStorage с БД...")

        all_users = await self._db.all_users()
        self._users_by_pk = {u.id: u for u in all_users}
        self._users_by_tg = {u.tg_id: u for u in all_users if u.tg_id is not None}
        self._users_by_vk = {u.vk_id: u for u in all_users if u.vk_id is not None}

        all_buttons = await self._db.all_buttons(only_active=False)
        self._buttons = {b.name: b for b in all_buttons}

        all_groups = await self._db.all_groups()
        new_groups: Dict[str, Group] = {}
        new_en_groups: Dict[str, str] = {}
        for g in all_groups:
            if not g.en_name:
                clean = g.name.lower().replace(' ', '_')
                g.en_name = translit(clean, language_code='ru', reversed=True)
            new_groups[g.name] = g
            new_en_groups[g.en_name] = g.name
        self._groups = new_groups
        self._en_groups = new_en_groups


        all_files = await self._db.all_files()
        self._files = {f.name: f for f in all_files}
        self.invalidate_file_cache()

        moders = await self._db.list_tg_id_moders()
        self._moderators_tg = set(moders or [])

        self._medals = {m.code: m for m in await self._db.all_medals()}

        logger.info(
            f"Storage готов: {len(self._users_by_tg)} TG / {len(self._users_by_vk)} VK юзеров, "
            f"{len(self._buttons)} кнопок, {len(self._files)} файлов."
        )


    async def shutdown(self) -> None:
        """Сброс отложенного буфера в БД перед остановкой приложения."""
        await self._buffer.flush()
    # ================= USERS =================

    async def get_user(
        self, *, pk: Optional[int] = None, tg_id: Optional[int] = None, vk_id: Optional[int] = None
    ) -> Optional[User]:
        if pk is not None and pk in self._users_by_pk:
            return self._users_by_pk[pk]
        if tg_id is not None and tg_id in self._users_by_tg:
            return self._users_by_tg[tg_id]
        if vk_id is not None and vk_id in self._users_by_vk:
            return self._users_by_vk[vk_id]

        user = None
        if pk is not None:
            user = await self._db.get_user(pk, 'id')
        elif tg_id is not None:
            user = await self._db.get_user(tg_id, 'tg_id')
        elif vk_id is not None:
            user = await self._db.get_user(vk_id, 'vk_id')

        if user and not user.deleted:
            self._index_user(user)
        return user

    async def get_all_users(self, include_deleted: bool = False) -> List[User]:
        if include_deleted:
            active = list(self._users_by_pk.values())
            deleted = await self._db.all_deleted_users()
            return active + (deleted or [])
        return list(self._users_by_pk.values())

    async def save_user(self, user: User, immediate: bool = False) -> User:
        if immediate or user.id is None:
            await self._db.add_user(user)
            if not user.deleted:
                self._index_user(user)
            else:
                self._remove_user_from_index(user)
        else:
            self._index_user(user)
            await self._buffer.write("users", user.id, user)
        return user

    async def batch_save_users(self, users: List[User]) -> None:
        items = []
        for u in users:
            if u.id is not None:
                self._index_user(u)
                items.append((u.id, u))
        if items:
            await self._buffer.batch_write("users", items)

    async def delete_user(self, user: User) -> None:
        user.deleted = True
        self._remove_user_from_index(user)
        await self._db.del_user(user)

    def _index_user(self, user: User) -> None:
        if user.id is not None:
            self._users_by_pk[user.id] = user
        if user.tg_id is not None:
            self._users_by_tg[user.tg_id] = user
        if user.vk_id is not None:
            self._users_by_vk[user.vk_id] = user

    def _remove_user_from_index(self, user: User) -> None:
        if user.id is not None:
            self._users_by_pk.pop(user.id, None)
        if user.tg_id is not None:
            self._users_by_tg.pop(user.tg_id, None)
        if user.vk_id is not None:
            self._users_by_vk.pop(user.vk_id, None)

    # ================= BUTTONS & GROUPS =================

    async def get_button(self, name: str) -> Optional[Button]:
        return self._buttons.get(name)

    async def get_button_by_id(self, button_id: int) -> Optional[Button]:
        for b in self._buttons.values():
            if b.id == button_id:
                return b
        return await self._db.get_button(button_id)

    async def get_buttons(self, only_active: bool = True) -> List[Button]:
        btns = list(self._buttons.values())
        if only_active:
            btns = [b for b in btns if b.active]
        return sorted(btns, key=lambda x: x.sort)

    async def save_button(self, button: Button, immediate: bool = False) -> None:
        self._buttons[button.name] = button
        if immediate or button.id is None:
            await self._db.add_button(button)
            all_btns = await self._db.all_buttons(only_active=False)
            self._buttons = {b.name: b for b in all_btns}
        else:
            await self._buffer.write("buttons", button.name, button)

    async def delete_button(self, name: str) -> None:
        self._buttons.pop(name, None)
        await self._db.del_button(name)

    async def set_button_group(self, btn_id: int, gr_id: int) -> None:
        await self._db.set_button_group(btn_id, gr_id)
        all_btns = await self._db.all_buttons(only_active=False)
        self._buttons = {b.name: b for b in all_btns}

    async def get_group(self, *, name: Optional[str] = None, en_name: Optional[str] = None) -> Optional[Group]:
        if name:
            return self._groups.get(name)
        if en_name:
            ru_name = self._en_groups.get(en_name)
            return self._groups.get(ru_name) if ru_name else None
        return None

    async def get_all_groups(self) -> List[Group]:
        return list(self._groups.values())

    async def save_group(self, group: Group) -> None:
        if not group.en_name:
            clean = group.name.lower().replace(' ', '_')
            group.en_name = translit(clean, language_code='ru', reversed=True)
        await self._db.add_group(group)
        self._groups[group.name] = group
        self._en_groups[group.en_name] = group.name

    async def batch_save_buttons(self, buttons: List[Button]) -> None:
        items = []
        for b in buttons:
            self._buttons[b.name] = b
            items.append((b.name, b))
        if items:
            await self._buffer.batch_write("buttons", items)

    async def set_button_value(self, btn_name: str, attr: str, val: Any) -> bool:
        success = await self._db.set_button_value(btn_name, attr, val)
        if success:
            await self.reload_cache()
        return bool(success)

    async def set_group_value(self, gr_name: str, attr: str, val: Any) -> bool:
        success = await self._db.set_group_value(gr_name, attr, val)
        if success:
            await self.reload_cache()
        return bool(success)


    # ================= FILES & FILE CACHE =================

    async def get_file(self, name: str) -> Optional[File]:
        return self._files.get(name)

    async def get_all_files(self) -> List[File]:
        return list(self._files.values())

    async def save_file(self, file: File, immediate: bool = False) -> None:
        if immediate or file.id is None:
            self.invalidate_file_cache(file.name)
            await self._db.ubd_file(file)
            fresh = await self._db.get_file(file.name)
            self._files[file.name] = fresh or file
        else:
            self._files[file.name] = file
            await self._buffer.write("files", file.name, file)

    async def delete_file(self, name: str) -> None:
        self._files.pop(name, None)
        self.invalidate_file_cache(name)
        await self._db.del_file(name)

    def invalidate_file_cache(self, file_name: Optional[str] = None) -> None:
        """Сбрасывает прочитанные в память строки .txt файлов."""
        if file_name:
            self._external_file_cache.pop(file_name, None)
            logger.debug(f"Кэш файла '{file_name}' сброшен.")
        else:
            self._external_file_cache.clear()
            logger.debug("Весь файловый кэш сброшен.")

    async def get_tg_file_id(self, file_name: str) -> Optional[TgFileId]:
        return await self._db.get_file_tg_by_name(file_name)

    async def add_tg_file_id(self, file_id_obj: TgFileId) -> int:
        return await self._db.add_file_id(file_id_obj)

    # ================= GUESTS & MODERATORS =================

    async def get_guest(
        self, *, pk: Optional[int] = None, tg_id: Optional[int] = None, vk_id: Optional[int] = None
    ) -> Optional[Guest]:
        if pk is not None:
            return await self._db.get_guest(pk, 'id')
        if tg_id is not None:
            return await self._db.get_guest(tg_id, 'tg_id')
        if vk_id is not None:
            return await self._db.get_guest(vk_id, 'vk_id')
        return None

    async def get_all_guests(self) -> List[Guest]:
        return await self._db.all_guests()

    async def add_guest(self, guest: Guest) -> None:
        await self._db.add_guest(guest)

    async def delete_guest(self, guest_id: int) -> None:
        await self._db.del_guest(guest_id)

    async def approve_guest(self, guest_id: int) -> Optional[User]:
        """Атомарный перевод гостя в пользователи с мгновенной синхронизацией кэша."""
        guest = await self._db.get_guest(guest_id)
        if not guest:
            return None

        existing = await self.get_user(tg_id=guest.tg_id, vk_id=guest.vk_id)
        if existing:
            await self._db.del_guest(guest_id)
            return existing

        new_user = User(
            name=guest.name,
            tg_id=guest.tg_id,
            vk_id=guest.vk_id,
            vk_first_name=guest.vk_first_name,
            vk_last_name=guest.vk_last_name,
            tg_user_name=guest.tg_user_name,
            tg_first_name=guest.tg_first_name,
            tg_last_name=guest.tg_last_name,
        )

        await self._db.add_user(new_user)
        await self._db.del_guest(guest_id)
        self._index_user(new_user)
        return new_user

    def is_moderator(self, tg_id: int) -> bool:
        return tg_id in self._moderators_tg

    def get_moderator_tg_ids(self) -> set[int]:
        return self._moderators_tg.copy()

    async def get_moderator(self, user_pk: int) -> Optional[Moderator]:
        return await self._db.get_moderator(user_pk)

    async def get_all_moderators(self) -> List[Moderator]:
        return await self._db.all_moderators() or []

    async def add_moderator(self, user_pk: int) -> None:
        await self._db.add_moderator(user_pk)
        moders = await self._db.list_tg_id_moders()
        self._moderators_tg = set(moders or [])

    async def update_moderator(self, user_pk: int, attr: str, value: bool) -> None:
        await self._db.set_moderator_value(user_pk, attr, value)


    # ================= STATISTIC & ADM CHATS =================

    async def write_stat(self, event: DayStatistic) -> None:
        await self._db.write_stat(event)

    async def get_day_stat(self, only_statistical: bool = True) -> List[DayStatistic]:
        return await self._db.get_day_stat(only_statistical)

    async def get_user_day_stat(self, user_pk: int) -> List[DayStatistic]:
        return await self._db.get_day_stat_user(user_pk)

    async def clear_day_stat(self) -> None:
        await self._db.clear_day_stat()

    async def get_total_stat(self, limit: int = 50) -> List[TotalStatistic]:
        return await self._db.get_total_stat(limit)

    async def get_adm_chat(self, chat_id: int) -> Optional[AdmChat]:
        return await self._db.get_adm_chat(chat_id)

    async def get_all_adm_chats(self) -> List[AdmChat]:
        return await self._db.all_adm_chats()

    async def save_adm_chat(self, chat: AdmChat) -> None:
        await self._db.adm_chat_write(chat)

    async def update_adm_chat(self, chat_id: int, values: Dict[str, Any]) -> None:
        await self._db.adm_chat_upd_dict(chat_id, values)


    # МЕДАЛИ
    async def get_all_medals(self, only_active: bool = True) -> List[Medal]:
        medals_list = list(self._medals.values())
        if only_active:
            medals_list = [m for m in medals_list if m.active]
        return sorted(medals_list, key=lambda x: (x.category, x.id))

    async def get_medal(self, code: str) -> Optional[Medal]:
        return self._medals.get(code)

    async def create_medal(self, medal: Medal) -> Medal:
        created = await self._db.add_medal(medal)
        self._medals[created.code] = created
        return created

    async def award_medal(self, user_id: int, medal_id: int, comment: Optional[str] = None) -> None:
        await self._db.award_medal(user_id, medal_id, comment)

    async def has_medal(self, user_id: int, medal_id: int) -> bool:
        return await self._db.has_medal(user_id, medal_id)

    async def get_user_medals(self, user_id: int) -> List[UserMedal]:
        return await self._db.get_user_medals(user_id)

    async def update_total_stat(self, user_id: int, motive: str, add_clicks: int, add_medals: int = 0) -> None:
        await self._db.upsert_total_stat(user_id, motive, add_clicks, add_medals)

    async def get_user_totals(self, user_id: int) -> tuple[int, int]:
        return await self._db.get_user_totals_summary(user_id)

    async def get_all_time_leaderboard(self) -> List[tuple[int, int, int]]:
        return await self._db.get_all_time_leaderboard()


    # ================= ECONOMY & ORGANIZATIONS =================

    def _sync_user_balance_in_cache(self, user_id: int, new_balance: int) -> None:
        cached_user = self._users_by_pk.get(user_id)
        if cached_user is not None:
            cached_user.coins_balance = new_balance

    async def get_organization(self, org_id: int) -> Optional[Organization]:
        return await self._db.get_organization(org_id)

    async def get_organization_by_vk_group(self, vk_group_id: int) -> Optional[Organization]:
        return await self._db.get_organization_by_vk_group(vk_group_id)

    async def change_user_coins(
        self, *, user_id: int, org_id: int, amount: int, reason: str,
        description: Optional[str] = None, idempotency_key: Optional[str] = None
    ) -> tuple[int, bool]:
        new_balance, applied = await self._db.change_user_coins(
            user_id=user_id,
            org_id=org_id,
            amount=amount,
            reason=reason,
            description=description,
            idempotency_key=idempotency_key,
        )
        self._sync_user_balance_in_cache(user_id, new_balance)
        return new_balance, applied

    async def record_social_action(
        self, *, org_id: int, user_id: int, vk_group_id: int, vk_post_id: int,
        action_type: str, coins_awarded: int
    ) -> Optional[int]:
        new_balance = await self._db.record_social_action_and_reward(
            org_id=org_id,
            user_id=user_id,
            vk_group_id=vk_group_id,
            vk_post_id=vk_post_id,
            action_type=action_type,
            coins_awarded=coins_awarded,
        )
        if new_balance is not None:
            self._sync_user_balance_in_cache(user_id, new_balance)
        return new_balance

    async def create_donation(self, donation: Donation) -> Donation:
        return await self._db.create_donation(donation)

    async def approve_donation(self, donation_id: int, reviewer_user_id: int) -> tuple[Donation, Optional[int], bool]:
        donation, new_balance, applied = await self._db.approve_donation(donation_id, reviewer_user_id)
        if applied and new_balance is not None:
            self._sync_user_balance_in_cache(donation.user_id, new_balance)
        return donation, new_balance, applied

    async def reject_donation(
        self, donation_id: int, reviewer_user_id: int, reason: Optional[str] = None
    ) -> tuple[Donation, bool]:
        return await self._db.reject_donation(donation_id, reviewer_user_id, reason)

    async def get_donation(self, donation_id: int) -> Optional[Donation]:
        return await self._db.get_donation(donation_id)

    async def get_pending_donations(self, org_id: int) -> List[Donation]:
        return await self._db.get_pending_donations(org_id)

    async def get_user_transactions(self, user_id: int, limit: int = 20) -> List[CoinTransaction]:
        return await self._db.get_user_transactions(user_id, limit)

    async def get_active_vk_organizations(self) -> List[Organization]:
        return await self._db.get_active_vk_organizations()


    # 2д мир:
    async def get_or_create_player_world_profile(self, user_id: int, org_id: int):
        return await self._db.get_or_create_player_world_profile(user_id, org_id)

    async def get_org_world_snapshot(self, org_id: int):
        return await self._db.get_org_world_snapshot(org_id)

    async def update_player_position(self, user_id: int, x: int, y: int) -> None:
        await self._db.update_player_position(user_id, x, y)

    async def add_wall_post(self, plot_id: int, author_user_id: int, text: str):
        return await self._db.add_wall_post(plot_id, author_user_id, text)

    async def get_plot_wall_posts(self, plot_id: int, limit: int = 30):
        return await self._db.get_plot_wall_posts(plot_id, limit)

async def create_storage(db: Database, file_cache_dict: Optional[Dict[str, Any]] = None) -> StorageProtocol:
    storage = BotStorage(db, file_cache_dict=file_cache_dict)
    await storage.reload_cache()
    return storage

import datetime
from collections import defaultdict
from typing import Optional, List, Dict
import pytest

from database.models import (
    User, Button, File, Group, Guest,
    DayStatistic, Medal, UserMedal,
    Organization, CoinTransaction, SocialAction, Donation,
)


class FakeStorage:
    """Легкая in-memory реализация StorageProtocol для автотестов."""

    def __init__(self):
        self.users: Dict[int, User] = {}
        self.buttons: Dict[str, Button] = {}
        self.groups: Dict[str, Group] = {}
        self.files: Dict[str, File] = {}
        self.guests: Dict[int, Guest] = {}
        self.day_stats: List[DayStatistic] = []
        self.medals: Dict[str, Medal] = {}
        self.user_medals: List[UserMedal] = []
        self.totals: Dict[int, Dict[str, int]] = defaultdict(
            lambda: {"clicks": 0, "medals": 0, "days": 1}
        )
        self.organizations: Dict[int, Organization] = {
            1: Organization(
                id=1,
                name="Основной фонд",
                slug="default",
                vk_group_id=100500,
                coins_per_like=5,
                coins_per_repost=15,
                coins_per_comment=10,
                coins_per_100_rub=100,
                is_active=True,
            )
        }
        self.coin_transactions: List[CoinTransaction] = []
        self.social_actions: List[SocialAction] = []
        self.donations: Dict[int, Donation] = {}
        self._id_seq = 1

    def _next_id(self) -> int:
        val = self._id_seq
        self._id_seq += 1
        return val

    async def reload_cache(self) -> None:
        pass

    async def shutdown(self) -> None:
        pass

    async def get_user(self, *, pk: int = None, tg_id: int = None, vk_id: int = None) -> Optional[User]:
        for u in self.users.values():
            if pk is not None and u.id == pk:
                return u
            if tg_id is not None and u.tg_id == tg_id:
                return u
            if vk_id is not None and u.vk_id == vk_id:
                return u
        return None

    async def get_all_users(self, include_deleted: bool = False) -> List[User]:
        return [u for u in self.users.values() if include_deleted or not u.deleted]

    async def save_user(self, user: User, immediate: bool = False) -> User:
        if user.id is None:
            user.id = self._next_id()
        if getattr(user, "org_id", None) is None:
            user.org_id = 1
        if getattr(user, "coins_balance", None) is None:
            user.coins_balance = 0
        self.users[user.id] = user
        return user

    async def get_button(self, name: str) -> Optional[Button]:
        return self.buttons.get(name)

    async def save_button(self, button: Button, immediate: bool = False) -> None:
        if button.id is None:
            button.id = self._next_id()
        self.buttons[button.name] = button

    async def get_file(self, name: str) -> Optional[File]:
        return self.files.get(name)

    async def save_file(self, file: File, immediate: bool = False) -> None:
        if file.id is None:
            file.id = self._next_id()
        self.files[file.name] = file

    async def write_stat(self, event: DayStatistic) -> None:
        self.day_stats.append(event)

    async def get_day_stat(self, only_statistical: bool = True) -> List[DayStatistic]:
        if only_statistical:
            return [s for s in self.day_stats if s.statistical]
        return list(self.day_stats)

    async def clear_day_stat(self) -> None:
        self.day_stats.clear()

    async def get_all_medals(self, only_active: bool = True) -> List[Medal]:
        res = list(self.medals.values())
        return [m for m in res if not only_active or m.active]

    async def get_medal(self, code: str) -> Optional[Medal]:
        return self.medals.get(code)

    async def create_medal(self, medal: Medal) -> Medal:
        if medal.id is None:
            medal.id = self._next_id()
        if medal.active is None:
            medal.active = True
        self.medals[medal.code] = medal
        return medal

    async def award_medal(self, user_id: int, medal_id: int, comment: Optional[str] = None) -> None:
        medal_obj = next((m for m in self.medals.values() if m.id == medal_id), None)
        um = UserMedal(
            id=self._next_id(),
            user_id=user_id,
            medal_id=medal_id,
            awarded_at=datetime.datetime.now(),
            comment=comment,
            medal=medal_obj,
        )
        self.user_medals.insert(0, um)

    async def has_medal(self, user_id: int, medal_id: int) -> bool:
        return any(um.user_id == user_id and um.medal_id == medal_id for um in self.user_medals)

    async def get_user_medals(self, user_id: int) -> List[UserMedal]:
        return [um for um in self.user_medals if um.user_id == user_id]

    async def update_total_stat(self, user_id: int, motive: str, add_clicks: int, add_medals: int = 0) -> None:
        self.totals[user_id]["clicks"] += add_clicks
        self.totals[user_id]["medals"] += add_medals

    async def get_user_totals(self, user_id: int) -> tuple[int, int]:
        t = self.totals[user_id]
        return t["clicks"], t["days"]

    async def get_group(self, *, name: str = None, en_name: str = None) -> Optional[Group]:
        for g in self.groups.values():
            if name and g.name == name:
                return g
            if en_name and g.en_name == en_name:
                return g
        return None

    async def get_all_groups(self) -> List[Group]:
        return list(self.groups.values())

    async def save_group(self, group: Group) -> None:
        if group.id is None:
            group.id = self._next_id()
        self.groups[group.name] = group

    async def get_guest(self, *, pk: int = None, tg_id: int = None, vk_id: int = None) -> Optional[Guest]:
        for g in self.guests.values():
            if pk is not None and g.id == pk:
                return g
            if tg_id is not None and g.tg_id == tg_id:
                return g
            if vk_id is not None and g.vk_id == vk_id:
                return g
        return None

    async def add_guest(self, guest: Guest) -> None:
        if guest.id is None:
            guest.id = self._next_id()
        self.guests[guest.id] = guest
    async def get_organization(self, org_id: int) -> Optional[Organization]:
        return self.organizations.get(org_id)

    async def get_organization_by_vk_group(self, vk_group_id: int) -> Optional[Organization]:
        for org in self.organizations.values():
            if org.vk_group_id == vk_group_id and org.is_active:
                return org
        return None

    async def change_user_coins(
        self,
        *,
        user_id: int,
        org_id: int,
        amount: int,
        reason: str,
        description: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> tuple[int, bool]:
        if idempotency_key:
            for tx in self.coin_transactions:
                if tx.idempotency_key == idempotency_key:
                    return tx.balance_after, False

        user = await self.get_user(pk=user_id)
        if not user:
            raise ValueError(f"Пользователь id={user_id} не найден")

        current = getattr(user, "coins_balance", 0) or 0
        new_balance = current + amount
        if new_balance < 0:
            raise ValueError("Недостаточно монет на балансе")

        user.coins_balance = new_balance
        tx = CoinTransaction(
            id=self._next_id(),
            org_id=org_id,
            user_id=user_id,
            amount=amount,
            balance_after=new_balance,
            reason=reason,
            description=description,
            idempotency_key=idempotency_key,
            created_at=datetime.datetime.now(),
        )
        self.coin_transactions.append(tx)
        return new_balance, True

    async def record_social_action(
        self,
        *,
        org_id: int,
        user_id: int,
        vk_group_id: int,
        vk_post_id: int,
        action_type: str,
        coins_awarded: int,
    ) -> Optional[int]:
        for sa in self.social_actions:
            if (
                sa.org_id == org_id
                and sa.user_id == user_id
                and sa.vk_group_id == vk_group_id
                and sa.vk_post_id == vk_post_id
                and sa.action_type == action_type
            ):
                return None

        self.social_actions.append(
            SocialAction(
                id=self._next_id(),
                org_id=org_id,
                user_id=user_id,
                vk_group_id=vk_group_id,
                vk_post_id=vk_post_id,
                action_type=action_type,
                coins_awarded=coins_awarded,
                created_at=datetime.datetime.now(),
            )
        )
        new_balance, _ = await self.change_user_coins(
            user_id=user_id,
            org_id=org_id,
            amount=coins_awarded,
            reason=f"social_{action_type}",
            description=f"VK {action_type} post {vk_group_id}_{vk_post_id}",
            idempotency_key=f"social:{org_id}:{user_id}:{vk_group_id}:{vk_post_id}:{action_type}",
        )
        return new_balance

    async def create_donation(self, donation: Donation) -> Donation:
        if donation.id is None:
            donation.id = self._next_id()
        if donation.created_at is None:
            donation.created_at = datetime.datetime.now()
        self.donations[donation.id] = donation
        return donation

    async def approve_donation(
        self, donation_id: int, reviewer_user_id: int
    ) -> tuple[Donation, Optional[int], bool]:
        donation = self.donations.get(donation_id)
        if not donation:
            raise ValueError(f"Донат #{donation_id} не найден")
        if donation.status != "pending":
            return donation, None, False

        donation.status = "approved"
        donation.reviewed_by_user_id = reviewer_user_id
        donation.reviewed_at = datetime.datetime.now()

        new_balance, _ = await self.change_user_coins(
            user_id=donation.user_id,
            org_id=donation.org_id,
            amount=donation.coins_amount,
            reason="donation",
            description=f"Донат #{donation.id} ({donation.amount_rub} руб.)",
            idempotency_key=f"donation:{donation.id}",
        )
        return donation, new_balance, True

    async def reject_donation(
        self, donation_id: int, reviewer_user_id: int, reason: Optional[str] = None
    ) -> tuple[Donation, bool]:
        donation = self.donations.get(donation_id)
        if not donation:
            raise ValueError(f"Донат #{donation_id} не найден")
        if donation.status != "pending":
            return donation, False

        donation.status = "rejected"
        donation.reviewed_by_user_id = reviewer_user_id
        donation.reject_reason = reason
        donation.reviewed_at = datetime.datetime.now()
        return donation, True

    async def get_donation(self, donation_id: int) -> Optional[Donation]:
        return self.donations.get(donation_id)

    async def get_pending_donations(self, org_id: int) -> List[Donation]:
        return [d for d in self.donations.values() if d.org_id == org_id and d.status == "pending"]

    async def get_user_transactions(self, user_id: int, limit: int = 20) -> List[CoinTransaction]:
        user_txs = [tx for tx in self.coin_transactions if tx.user_id == user_id]
        return list(reversed(user_txs))[:limit]

    async def get_active_vk_organizations(self) -> List[Organization]:
        return [o for o in self.organizations.values() if o.is_active and o.vk_group_id]


@pytest.fixture
def storage():
    return FakeStorage()
from unittest.mock import AsyncMock
import pytest

from database.models import User, Organization, Donation
from database.storage import create_storage
from services.economy import EconomyService


@pytest.mark.asyncio
async def test_social_action_rewards_and_deduplication(storage):
    eco = EconomyService(storage)

    volunteer = User(id=10, name="Анна", vk_id=777001, org_id=1, coins_balance=0)
    await storage.save_user(volunteer, immediate=True)

    res1 = await eco.reward_social_action(
        vk_user_id=777001, vk_group_id=100500, vk_post_id=42, action_type="like"
    )
    assert res1 is not None and res1.awarded is True and res1.new_balance == 5

    res_dup = await eco.reward_social_action(
        vk_user_id=777001, vk_group_id=100500, vk_post_id=42, action_type="like"
    )
    assert res_dup is not None and res_dup.awarded is False and res_dup.new_balance == 5

    res_repost = await eco.reward_social_action(
        vk_user_id=777001, vk_group_id=100500, vk_post_id=42, action_type="repost"
    )
    res_comment = await eco.reward_social_action(
        vk_user_id=777001, vk_group_id=100500, vk_post_id=42, action_type="comment"
    )
    assert res_repost.new_balance == 20
    assert res_comment.new_balance == 30
    assert len(await storage.get_user_transactions(10)) == 3


@pytest.mark.asyncio
async def test_social_action_tenant_isolation(storage):
    eco = EconomyService(storage)

    storage.organizations[2] = Organization(
        id=2, name="Второй фонд", slug="fund2", vk_group_id=200900, is_active=True
    )
    user_fund2 = User(id=20, name="Борис", vk_id=888002, org_id=2, coins_balance=0)
    await storage.save_user(user_fund2, immediate=True)

    res = await eco.reward_social_action(
        vk_user_id=888002, vk_group_id=100500, vk_post_id=1, action_type="like"
    )
    assert res is None
    assert user_fund2.coins_balance == 0


@pytest.mark.asyncio
async def test_donation_flow_approve_and_idempotency(storage):
    eco = EconomyService(storage)

    donor = User(id=30, name="Виктор", tg_id=3030, org_id=1, coins_balance=10, role="user")
    treasurer = User(id=31, name="Казначей", tg_id=3131, org_id=1, coins_balance=0, role="user")
    stranger = User(id=32, name="Посторонний", tg_id=3232, org_id=1, coins_balance=0, role="user")

    await storage.save_user(donor, immediate=True)
    await storage.save_user(treasurer, immediate=True)
    await storage.save_user(stranger, immediate=True)
    storage.organizations[1].treasurer_user_id = treasurer.id

    donation = await eco.submit_donation(
        user_id=donor.id, amount_rub=550, source_platform="tg", receipt_ref="file_123"
    )
    assert donation.status == "pending" and donation.coins_amount == 550

    with pytest.raises(PermissionError):
        await eco.approve_donation(donation_id=donation.id, reviewer_user_id=stranger.id)

    res = await eco.approve_donation(donation_id=donation.id, reviewer_user_id=treasurer.id)
    assert res.applied is True and res.new_balance == 560 and donor.coins_balance == 560

    res_second = await eco.approve_donation(donation_id=donation.id, reviewer_user_id=treasurer.id)
    assert res_second.applied is False and donor.coins_balance == 560


@pytest.mark.asyncio
async def test_donation_reject_and_negative_balance_guard(storage):
    eco = EconomyService(storage)

    donor = User(id=40, name="Галина", vk_id=4040, org_id=1, coins_balance=50, role="user")
    admin = User(id=41, name="Админ", tg_id=4141, org_id=1, coins_balance=0, role="admin")
    await storage.save_user(donor, immediate=True)
    await storage.save_user(admin, immediate=True)

    donation = await eco.submit_donation(user_id=donor.id, amount_rub=1000, source_platform="vk")
    rej = await eco.reject_donation(
        donation_id=donation.id, reviewer_user_id=admin.id, reason="Нечитаемый скриншот"
    )
    assert rej.applied is True and rej.status == "rejected" and donor.coins_balance == 50

    with pytest.raises(ValueError, match="Недостаточно монет"):
        await storage.change_user_coins(user_id=donor.id, org_id=1, amount=-100, reason="shop_purchase")
    assert donor.coins_balance == 50


@pytest.mark.asyncio
async def test_bot_storage_cache_sync_on_economy_ops():
    db = AsyncMock()
    u1 = User(id=10, name="Денис", tg_id=111, org_id=1, coins_balance=100, deleted=False)
    db.all_users.return_value = [u1]
    db.all_buttons.return_value = []
    db.all_groups.return_value = []
    db.all_files.return_value = []
    db.list_tg_id_moders.return_value = []
    db.all_medals.return_value = []

    real_storage = await create_storage(db)

    db.record_social_action_and_reward.return_value = 115
    await real_storage.record_social_action(
        org_id=1, user_id=10, vk_group_id=100500, vk_post_id=7, action_type="repost", coins_awarded=15
    )
    assert (await real_storage.get_user(pk=10)).coins_balance == 115

    don = Donation(id=99, org_id=1, user_id=10, amount_rub=200, coins_amount=200, source_platform="tg")
    db.approve_donation.return_value = (don, 315, True)
    await real_storage.approve_donation(99, reviewer_user_id=1)
    assert (await real_storage.get_user(pk=10)).coins_balance == 315

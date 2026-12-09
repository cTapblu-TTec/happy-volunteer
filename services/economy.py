import math
from typing import Literal, Optional
from pydantic import BaseModel, Field

from database.models import Donation, Organization, User
from database.storage import StorageProtocol


class RewardResult(BaseModel):
    awarded: bool
    coins_delta: int
    new_balance: int
    reason: str


class DonationResult(BaseModel):
    donation_id: int
    user_id: int
    org_id: int
    amount_rub: int
    coins_amount: int
    status: str
    applied: bool
    new_balance: Optional[int] = None


class EconomyService:
    """Единый сервис экономики фонда (мультитенантный, независимый от TG/VK/HTTP)."""

    def __init__(self, storage: StorageProtocol):
        self.storage = storage

    async def reward_social_action(
        self,
        *,
        vk_user_id: int,
        vk_group_id: int,
        vk_post_id: int,
        action_type: Literal["like", "repost", "comment"],
    ) -> Optional[RewardResult]:
        """Начисляет монеты за лайк/репост/комментарий, если юзер и группа зарегистрированы."""
        org = await self.storage.get_organization_by_vk_group(vk_group_id)
        if not org:
            return None

        user = await self.storage.get_user(vk_id=vk_user_id)
        if not user or user.deleted or user.org_id != org.id:
            return None

        tariff_map = {
            "like": org.coins_per_like,
            "repost": org.coins_per_repost,
            "comment": org.coins_per_comment,
        }
        coins = tariff_map.get(action_type, 0)
        if coins <= 0:
            return None

        new_balance = await self.storage.record_social_action(
            org_id=org.id,
            user_id=user.id,
            vk_group_id=vk_group_id,
            vk_post_id=vk_post_id,
            action_type=action_type,
            coins_awarded=coins,
        )
        if new_balance is None:
            return RewardResult(
                awarded=False,
                coins_delta=0,
                new_balance=user.coins_balance,
                reason=f"social_{action_type}",
            )

        return RewardResult(
            awarded=True,
            coins_delta=coins,
            new_balance=new_balance,
            reason=f"social_{action_type}",
        )

    async def submit_donation(
        self,
        *,
        user_id: int,
        amount_rub: int,
        source_platform: Literal["tg", "vk"],
        receipt_ref: Optional[str] = None,
        comment: Optional[str] = None,
    ) -> Donation:
        """Создает заявку на подтверждение пожертвования казначею."""
        if amount_rub <= 0:
            raise ValueError("Сумма пожертвования должна быть больше 0")

        user = await self.storage.get_user(pk=user_id)
        if not user or user.deleted:
            raise ValueError("Пользователь не найден")

        org = await self.storage.get_organization(user.org_id)
        if not org or not org.is_active:
            raise ValueError("Организация не найдена или неактивна")

        coins_amount = max(1, math.floor((amount_rub / 100) * org.coins_per_100_rub))

        donation = Donation(
            org_id=org.id,
            user_id=user.id,
            amount_rub=amount_rub,
            coins_amount=coins_amount,
            source_platform=source_platform,
            receipt_ref=receipt_ref,
            comment=comment,
            status="pending",
        )
        return await self.storage.create_donation(donation)

    async def approve_donation(self, *, donation_id: int, reviewer_user_id: int) -> DonationResult:
        """Подтверждение доната казначеем или админом фонда."""
        donation = await self.storage.get_donation(donation_id)
        if not donation:
            raise ValueError(f"Донат #{donation_id} не найден")

        await self._verify_treasurer_rights(donation.org_id, reviewer_user_id)

        updated, new_balance, applied = await self.storage.approve_donation(donation_id, reviewer_user_id)
        return DonationResult(
            donation_id=updated.id,
            user_id=updated.user_id,
            org_id=updated.org_id,
            amount_rub=updated.amount_rub,
            coins_amount=updated.coins_amount,
            status=updated.status,
            applied=applied,
            new_balance=new_balance,
        )

    async def reject_donation(
        self, *, donation_id: int, reviewer_user_id: int, reason: Optional[str] = None
    ) -> DonationResult:
        """Отклонение заявки на донат."""
        donation = await self.storage.get_donation(donation_id)
        if not donation:
            raise ValueError(f"Донат #{donation_id} не найден")

        await self._verify_treasurer_rights(donation.org_id, reviewer_user_id)

        updated, applied = await self.storage.reject_donation(donation_id, reviewer_user_id, reason)
        return DonationResult(
            donation_id=updated.id,
            user_id=updated.user_id,
            org_id=updated.org_id,
            amount_rub=updated.amount_rub,
            coins_amount=updated.coins_amount,
            status=updated.status,
            applied=applied,
        )

    async def _verify_treasurer_rights(self, org_id: int, reviewer_user_id: int) -> None:
        reviewer = await self.storage.get_user(pk=reviewer_user_id)
        if not reviewer or reviewer.deleted:
            raise PermissionError("Проверяющий пользователь не найден")

        if reviewer.role in ("admin", "superadmin"):
            return

        org = await self.storage.get_organization(org_id)
        if not org or org.treasurer_user_id != reviewer_user_id:
            raise PermissionError("Только казначей фонда или администратор может проверять донаты")

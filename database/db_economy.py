import datetime
from typing import List, Optional, Tuple
from sqlalchemy import select, and_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User, Organization, CoinTransaction, SocialAction, Donation


async def get_organization(session: AsyncSession, org_id: int) -> Optional[Organization]:
    res = await session.execute(select(Organization).where(Organization.id == org_id))
    return res.scalar_one_or_none()


async def get_organization_by_vk_group(session: AsyncSession, vk_group_id: int) -> Optional[Organization]:
    res = await session.execute(
        select(Organization).where(
            and_(Organization.vk_group_id == vk_group_id, Organization.is_active == True)
        )
    )
    return res.scalar_one_or_none()


async def change_user_coins(
    session: AsyncSession,
    *,
    user_id: int,
    org_id: int,
    amount: int,
    reason: str,
    description: Optional[str] = None,
    idempotency_key: Optional[str] = None,
) -> Tuple[int, bool]:
    """
    Атомарно изменяет баланс монет пользователя через SELECT ... FOR UPDATE.
    Возвращает (актуальный_баланс, была_ли_проведена_новая_операция).
    """
    if idempotency_key:
        existing_tx = await session.execute(
            select(CoinTransaction).where(CoinTransaction.idempotency_key == idempotency_key)
        )
        tx = existing_tx.scalar_one_or_none()
        if tx is not None:
            return tx.balance_after, False

    res = await session.execute(
        select(User).where(User.id == user_id).with_for_update()
    )
    user = res.scalar_one_or_none()
    if user is None:
        raise ValueError(f"Пользователь id={user_id} не найден")

    new_balance = user.coins_balance + amount
    if new_balance < 0:
        raise ValueError("Недостаточно монет на балансе")

    user.coins_balance = new_balance

    tx = CoinTransaction(
        org_id=org_id,
        user_id=user_id,
        amount=amount,
        balance_after=new_balance,
        reason=reason,
        description=description,
        idempotency_key=idempotency_key,
    )
    session.add(tx)
    await session.flush()
    return new_balance, True


async def record_social_action_and_reward(
    session: AsyncSession,
    *,
    org_id: int,
    user_id: int,
    vk_group_id: int,
    vk_post_id: int,
    action_type: str,
    coins_awarded: int,
) -> Optional[int]:
    """
    Фиксирует действие в ВК (ON CONFLICT DO NOTHING) и начисляет монеты.
    Возвращает новый баланс, если действие учтено впервые, иначе None.
    """
    stmt = (
        pg_insert(SocialAction)
        .values(
            org_id=org_id,
            user_id=user_id,
            vk_group_id=vk_group_id,
            vk_post_id=vk_post_id,
            action_type=action_type,
            coins_awarded=coins_awarded,
        )
        .on_conflict_do_nothing(constraint="uq_social_action_unique_event")
        .returning(SocialAction.id)
    )
    res = await session.execute(stmt)
    inserted_id = res.scalar_one_or_none()
    if inserted_id is None:
        return None  # Дубль — монеты уже были начислены ранее

    new_balance, _ = await change_user_coins(
        session,
        user_id=user_id,
        org_id=org_id,
        amount=coins_awarded,
        reason=f"social_{action_type}",
        description=f"VK {action_type} post {vk_group_id}_{vk_post_id}",
        idempotency_key=f"social:{org_id}:{user_id}:{vk_group_id}:{vk_post_id}:{action_type}",
    )
    return new_balance


async def create_donation(session: AsyncSession, donation: Donation) -> Donation:
    session.add(donation)
    await session.flush()
    return donation


async def get_donation(session: AsyncSession, donation_id: int, for_update: bool = False) -> Optional[Donation]:
    stmt = select(Donation).where(Donation.id == donation_id)
    if for_update:
        stmt = stmt.with_for_update()
    res = await session.execute(stmt)
    return res.scalar_one_or_none()


async def get_pending_donations(session: AsyncSession, org_id: int) -> List[Donation]:
    stmt = (
        select(Donation)
        .where(and_(Donation.org_id == org_id, Donation.status == "pending"))
        .order_by(Donation.created_at.asc())
    )
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def get_user_transactions(session: AsyncSession, user_id: int, limit: int = 20) -> List[CoinTransaction]:
    stmt = (
        select(CoinTransaction)
        .where(CoinTransaction.user_id == user_id)
        .order_by(CoinTransaction.created_at.desc(), CoinTransaction.id.desc())
        .limit(limit)
    )
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def get_active_vk_organizations(session: AsyncSession) -> List[Organization]:
    res = await session.execute(
        select(Organization).where(
            and_(Organization.is_active == True, Organization.vk_group_id.is_not(None))
        )
    )
    return list(res.scalars().all())

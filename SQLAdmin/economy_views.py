from sqladmin import action
from starlette.requests import Request
from starlette.responses import RedirectResponse

from SQLAdmin.model_view import MyModelView
from database.models import Organization, Donation, CoinTransaction, SocialAction
from services.economy import EconomyService


class OrganizationAdmin(MyModelView, model=Organization):
    name = "Фонд"
    name_plural = "Фонды (Организации)"
    icon = "fa-solid fa-building-ngo"
    category = "Экономика и 2D-мир"

    column_labels = {
        Organization.name: "Название фонда",
        Organization.slug: "Код (slug)",
        Organization.vk_group_id: "ID группы ВК",
        Organization.vk_confirmation_token: "VK Confirmation Token",
        Organization.vk_secret_key: "VK Secret Key",
        Organization.treasurer: "Казначей фонда",
        Organization.coins_per_like: "Монет за лайк",
        Organization.coins_per_repost: "Монет за репост",
        Organization.coins_per_comment: "Монет за коммент",
        Organization.coins_per_100_rub: "Монет за 100 ₽",
        Organization.is_active: "Активен",
    }
    column_list = [
        Organization.id,
        Organization.name,
        Organization.slug,
        Organization.vk_group_id,
        Organization.treasurer,
        Organization.coins_per_like,
        Organization.coins_per_repost,
        Organization.coins_per_comment,
        Organization.coins_per_100_rub,
        Organization.is_active,
    ]
    form_columns = [
        Organization.name,
        Organization.slug,
        Organization.vk_group_id,
        Organization.vk_confirmation_token,
        Organization.vk_secret_key,
        Organization.treasurer,
        Organization.coins_per_like,
        Organization.coins_per_repost,
        Organization.coins_per_comment,
        Organization.coins_per_100_rub,
        Organization.is_active,
    ]

    column_searchable_list = [Organization.name, Organization.slug]


class DonationAdmin(MyModelView, model=Donation):
    name = "Пожертвование"
    name_plural = "Пожертвования (Донаты)"
    icon = "fa-solid fa-hand-holding-dollar"
    category = "Экономика и 2D-мир"

    column_list = [
        Donation.id,
        Donation.org_id,
        Donation.user_id,
        Donation.amount_rub,
        Donation.coins_amount,
        Donation.status,
        Donation.source_platform,
        Donation.reviewed_by_user_id,
        Donation.created_at,
    ]
    column_searchable_list = [Donation.status, Donation.source_platform]
    column_sortable_list = [Donation.id, Donation.amount_rub, Donation.status, Donation.created_at]
    column_default_sort = [("created_at", True)]

    @action(
        name="approve_donations_web",
        label="✅ Подтвердить и начислить монеты",
        confirmation_message="Подтвердить выбранные заявки и начислить монеты волонтерам?",
        add_in_detail=True,
        add_in_list=True,
    )
    async def approve_donations_web(self, request: Request):
        pks = [int(pk) for pk in request.query_params.get("pks", "").split(",") if pk.isdigit()]
        if pks and self.storage:
            admins = [u for u in await self.storage.get_all_users() if u.role in ("admin", "superadmin")]
            reviewer_id = admins[0].id if admins else 1
            eco = EconomyService(self.storage)
            for don_id in pks:
                try:
                    await eco.approve_donation(donation_id=don_id, reviewer_user_id=reviewer_id)
                except Exception:
                    pass
        return RedirectResponse(request.url_for("admin:list", identity=self.identity))


class CoinTransactionAdmin(MyModelView, model=CoinTransaction):
    name = "Транзакция монет"
    name_plural = "Журнал монет"
    icon = "fa-solid fa-coins"
    category = "Экономика и 2D-мир"

    can_create = False
    can_edit = False
    can_delete = False

    column_list = [
        CoinTransaction.id,
        CoinTransaction.org_id,
        CoinTransaction.user_id,
        CoinTransaction.amount,
        CoinTransaction.balance_after,
        CoinTransaction.reason,
        CoinTransaction.description,
        CoinTransaction.created_at,
    ]
    column_searchable_list = [CoinTransaction.reason, CoinTransaction.description]
    column_sortable_list = [CoinTransaction.id, CoinTransaction.amount, CoinTransaction.created_at]
    column_default_sort = [("id", True)]


class SocialActionAdmin(MyModelView, model=SocialAction):
    name = "Активность ВК"
    name_plural = "Активность в соцсетях"
    icon = "fa-solid fa-heart"
    category = "Экономика и 2D-мир"

    can_create = False
    can_edit = False
    can_delete = False

    column_list = [
        SocialAction.id,
        SocialAction.org_id,
        SocialAction.user_id,
        SocialAction.vk_group_id,
        SocialAction.vk_post_id,
        SocialAction.action_type,
        SocialAction.coins_awarded,
        SocialAction.created_at,
    ]
    column_searchable_list = [SocialAction.action_type]
    column_sortable_list = [SocialAction.id, SocialAction.vk_post_id, SocialAction.created_at]
    column_default_sort = [("id", True)]

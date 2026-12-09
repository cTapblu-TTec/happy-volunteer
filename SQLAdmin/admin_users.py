from markupsafe import Markup
from sqladmin import action
from sqlalchemy import select
from starlette.requests import Request
from starlette.responses import RedirectResponse

from SQLAdmin.model_view import MyModelView
from database.models import User
from utils.log import log


class UserAdmin(MyModelView, model=User):
    can_create = False
    can_edit = True
    can_delete = False
    can_view_details = True
    can_export = True

    name = "Пользователь"
    name_plural = "Пользователи"
    page_size = 25
    icon = "fa-solid fa-user-shield"

    column_labels = {
        User.name: "Имя в боте",
        User.tg_id: 'TG ID',
        User.vk_id: "VK ID",
        User.vk_first_name: "Имя в VK",
        User.vk_last_name: "Фамилия в VK",
        User.tg_user_name: 'Никнейм в TG',
        User.tg_first_name: "Имя в TG",
        User.tg_last_name: "Фамилия в TG",
        User.rank: 'Звание',
        User.role: 'Статус',
        User.created_at: 'Дата регистрации',
        User.last_button: 'Последнее действие',
        User.use_many_blocks: 'Режим «Много блоков»',
        User.user_medals: 'Награды',
        User.org_id: "Фонд (Org ID)",
        User.coins_balance: "💰 Монеты",
    }

    column_details_exclude_list = [User.deleted, User.child_name, User.menu, User.id, User.menu_mess_id]

    column_list = [
        User.id, User.org_id, User.coins_balance, User.tg_id, User.vk_id,
        User.name, User.vk_first_name, User.vk_last_name,
        User.tg_user_name, User.role, User.created_at
    ]
    column_searchable_list = [
        User.name, User.tg_id, User.vk_id,
        User.vk_first_name, User.vk_last_name, User.tg_user_name
    ]
    column_sortable_list = [User.name, User.coins_balance, User.created_at]
    column_default_sort = [("created_at", True)]

    column_formatters = {
        User.created_at: lambda m, a: m.created_at.strftime("%d.%m.%Y"),
        User.tg_user_name: lambda m, a: Markup(
            f'<a href="https://t.me{m.tg_user_name}/" target="_blank">@{m.tg_user_name}</a>') if m.tg_user_name else "—",
        User.user_medals: lambda m, a: ", ".join(
            um.medal.name for um in (m.user_medals or []) if um.medal
        ) or "Пока нет"
    }

    form_columns = [User.name, User.org_id, User.rank, User.role, User.vk_id, User.tg_id]


    def list_query(self, request: Request):
        return select(User).where(User.deleted == False)

    @action(
        name="del_users",
        label="В архив (Soft Delete)",
        confirmation_message="Пометить выбранных пользователей как удаленных?",
        add_in_detail=True,
        add_in_list=True,
    )
    async def del_users(self, request: Request):
        pks = request.query_params.get("pks", "").split(",")
        if not pks:
            return RedirectResponse(request.url_for("admin:list", identity=self.identity))

        for pk in pks:
            if not pk:
                continue
            user = await self.storage.get_user(pk=int(pk))
            if user and not user.deleted:
                await self.storage.delete_user(user)
                await log.write(f"Admin [WEB] отправил в архив юзера id={user.id} ({user.name})")

        return RedirectResponse(request.url_for("admin:list", identity=self.identity))

    @action(
        name="open_trash",
        label="🗑 Корзина пользователей (архив)",
        add_in_detail=False,
        add_in_list=True,
    )
    async def open_trash(self, request: Request):
        return RedirectResponse(url="/admin/deleted/list", status_code=302)

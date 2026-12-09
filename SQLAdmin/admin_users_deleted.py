from sqladmin import action
from sqlalchemy import select
from starlette.requests import Request
from starlette.responses import RedirectResponse

from SQLAdmin.model_view import MyModelView
from database.models import User
from utils.log import log


class UsDeletedAdmin(MyModelView, model=User):
    identity = "users-deleted"

    def is_visible(self, request: Request) -> bool:
        return False

    can_create = False
    can_edit = False
    can_delete = False
    can_view_details = True
    can_export = False

    name = "Удаленный пользователь"
    name_plural = "Корзина пользователей"
    icon = "fa-solid fa-user-slash"

    column_labels = {
        User.name: "Имя в боте",
        User.tg_id: 'TG ID',
        User.vk_id: 'VK ID',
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
        User.user_medals: 'Награды'
    }

    column_details_exclude_list = [User.deleted, User.child_name, User.menu, User.id, User.menu_mess_id]

    column_list = [
        User.tg_id, User.vk_id, User.name, User.vk_first_name,
        User.vk_last_name, User.tg_user_name, User.created_at
    ]

    column_formatters = {
        User.created_at: lambda m, a: m.created_at.strftime("%d.%m.%Y %H:%M")
    }

    def list_query(self, request: Request):
        return select(User).where(User.deleted == True)

    @action(
        name="re_user",
        label="Восстановить",
        confirmation_message="Восстановить выбранных пользователей?",
        add_in_detail=True,
        add_in_list=True,
    )
    async def restore_users(self, request: Request):
        pks = request.query_params.get("pks", "").split(",")
        if not pks:
            return RedirectResponse(request.url_for("admin:list", identity=self.identity))

        for pk in pks:
            if not pk:
                continue
            user = await self.storage.get_user(pk=int(pk))
            if user and user.deleted:
                user.deleted = False
                await self.storage.save_user(user, immediate=True)
                await log.write(f"Admin [WEB] восстановил юзера id={user.id} (tg={user.tg_id}, vk={user.vk_id})")

        return RedirectResponse(request.url_for("admin:list", identity=self.identity))


    @action(
        name="back_to_users",
        label="⬅️ К активным пользователям",
        add_in_detail=False,
        add_in_list=True,
    )
    async def back_to_users(self, request: Request):
        return RedirectResponse(url="/admin/user/list", status_code=302)


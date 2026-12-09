import logging

from sqladmin import action
from starlette.requests import Request
from starlette.responses import RedirectResponse

from SQLAdmin.model_view import MyModelView
from database.models import Guest
from database.storage import StorageProtocol
from utils.log import log

logger = logging.getLogger(__name__)


class GuestAdmin(MyModelView, model=Guest):
    storage: StorageProtocol

    name = "Одобрение гостя"
    name_plural = "Заявки от гостей"
    icon = "fa-solid fa-user-clock"
    page_size = 25

    can_create = False
    can_edit = False
    can_delete = True
    can_view_details = True
    can_export = True

    column_labels = {
        Guest.id: "ID",
        Guest.name: "Имя (ручное)",
        Guest.vk_id: "VK ID",
        Guest.vk_first_name: "Имя в VK",
        Guest.vk_last_name: "Фамилия в VK",
        Guest.tg_id: "Telegram ID",
        Guest.tg_user_name: "Ник @",
        Guest.tg_first_name: "Имя в TG",
        Guest.tg_last_name: "Фамилия в TG",
        Guest.created_at: "Дата обращения"
    }

    column_list = [
        Guest.name, Guest.vk_id, Guest.vk_first_name, Guest.vk_last_name,
        Guest.tg_id, Guest.tg_user_name, Guest.created_at
    ]

    column_formatters = {
        Guest.created_at: lambda m, a: m.created_at.strftime('%d.%m.%y %H:%M') if m.created_at else "-"
    }

    @action(
        name="approve_guests",
        label="Одобрить выбранных",
        add_in_detail=True,
        add_in_list=True,
    )
    async def approve_guests_action(self, request: Request):
        """Массовое превращение гостей в полноправных пользователей."""
        pks = request.query_params.get("pks", "").split(",")
        added_count = 0

        for pk in pks:
            if not pk:
                continue

            new_user = await self.storage.approve_guest(int(pk))
            if new_user:
                added_count += 1
                await log.write(f"Admin [WEB] добавил юзера id={new_user.id} (tg={new_user.tg_id}, vk={new_user.vk_id})")
                logger.info(f"Админ через SQLAdmin добавил юзера id={new_user.id} (tg={new_user.tg_id}, vk={new_user.vk_id})")

        if added_count > 0:
            return RedirectResponse(url='/admin/user/list', status_code=302)

        return RedirectResponse(url=request.url_for("admin:list", identity=self.identity))



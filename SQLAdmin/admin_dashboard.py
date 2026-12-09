import logging

from sqladmin import BaseView, expose
from starlette.requests import Request

from database.storage import StorageProtocol
from utils.statistic_utils import get_sorted_stat

logger = logging.getLogger("admin.dashboard")


class DashboardAdmin(BaseView):
    storage: StorageProtocol
    name = "Статистика"
    icon = "fa-solid fa-house"
    identity = "stats"

    def is_visible(self, request: Request) -> bool:
        return True

    @expose(path="/stats")
    async def stats_page(self, request: Request):
        logger.info("Вызов главной страницы дашборда")

        storage: StorageProtocol = getattr(self, "storage", None)

        list_users, list_buttons = [], []
        total_stats_list = []
        today_clicks = 0
        total_users = 0
        total_buttons = 0

        if storage:
            try:
                all_users = await storage.get_all_users(include_deleted=False)
                all_buttons = await storage.get_buttons(only_active=False)
                total_users = len(all_users)
                total_buttons = len(all_buttons)

                total_stats_list = await storage.get_total_stat(limit=10)
                raw_stats = await storage.get_day_stat(only_statistical=False)

                list_users, list_buttons = await get_sorted_stat(storage, raw_stats)
                today_clicks = sum(u.clicks for u in list_users)

            except Exception as e:
                logger.error(f"Ошибка при формировании статистики: {e}", exc_info=True)

        return await self.templates.TemplateResponse(
            request=request,
            name="stats.html",
            context={
                "request": request,
                "total_users": total_users,
                "total_buttons": total_buttons,
                "today_clicks": today_clicks,
                "list_users": list_users,
                "list_buttons": list_buttons,
                "total_stats_list": total_stats_list
            }
        )



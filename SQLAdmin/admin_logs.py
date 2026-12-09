import os
from sqladmin import BaseView, expose
from starlette.requests import Request
from starlette.responses import RedirectResponse

from utils.log import USERS_LOG_PATH, ADMIN_LOG_PATH


def _read_log_lines(path: str, search: str = "", limit: int = 300) -> list[str]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()[-limit:]
    lines.reverse()  # Свежие записи сверху
    if search:
        q = search.lower()
        lines = [line for line in lines if q in line.lower()]
    return [line.strip() for line in lines if line.strip()]


def _clear_log_file(path: str):
    if os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.truncate(0)


class UserLogsAdmin(BaseView):
    name = "Лог волонтеров"
    icon = "fa-solid fa-users-viewfinder"

    @expose("/logs/users", methods=["GET", "POST"])
    async def user_logs_page(self, request: Request):
        if request.method == "POST":
            _clear_log_file(USERS_LOG_PATH)
            return RedirectResponse(url="/admin/logs/users", status_code=303)

        search = (request.query_params.get("q") or "").strip()
        lines = _read_log_lines(USERS_LOG_PATH, search=search)

        return await self.templates.TemplateResponse(
            request,
            "action_logs.html",
            context={
                "title": "Журнал действий волонтеров (TG + VK)",
                "lines": lines,
                "search": search,
                "action_url": "/admin/logs/users",
            },
        )


class AdminLogsAdmin(BaseView):
    name = "Лог админов"
    icon = "fa-solid fa-shield-halved"

    @expose("/logs/admin", methods=["GET", "POST"])
    async def admin_logs_page(self, request: Request):
        if request.method == "POST":
            _clear_log_file(ADMIN_LOG_PATH)
            return RedirectResponse(url="/admin/logs/admin", status_code=303)

        search = (request.query_params.get("q") or "").strip()
        lines = _read_log_lines(ADMIN_LOG_PATH, search=search)

        return await self.templates.TemplateResponse(
            request,
            "action_logs.html",
            context={
                "title": "Журнал действий администраторов",
                "lines": lines,
                "search": search,
                "action_url": "/admin/logs/admin",
            },
        )


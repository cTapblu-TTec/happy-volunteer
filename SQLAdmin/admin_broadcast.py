import asyncio
from sqladmin import BaseView, expose
from starlette.requests import Request
from starlette.responses import RedirectResponse

from utils.broadcaster import broadcast_state, run_broadcast
from utils.log import log


class BroadcastAdmin(BaseView):
    name = "Рассылка"
    icon = "fa-solid fa-paper-plane"

    @expose("/broadcast", methods=["GET", "POST"])
    async def broadcast_page(self, request: Request):
        error = None
        if request.method == "POST":
            form = await request.form()
            text = (form.get("text") or "").strip()
            target = form.get("target") or "all"
            skip_vk_if_tg = form.get("skip_vk_if_tg") == "on"

            if not text:
                error = "Введите текст сообщения для рассылки."
            elif broadcast_state["is_running"]:
                error = "Предыдущая рассылка еще выполняется. Дождитесь ее завершения."
            else:
                asyncio.create_task(run_broadcast(self.storage, text, target, skip_vk_if_tg))
                await log.write(f"Admin [WEB] сделал рассылку сообщения :'{text}'")
                return RedirectResponse(url="/admin/broadcast", status_code=303)

        return await self.templates.TemplateResponse(
            request,
            "broadcast.html",
            context={
                "state": broadcast_state,
                "error": error,
            },
        )



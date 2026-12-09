import uvicorn
import os
from fastapi.staticfiles import StaticFiles
from api.world import world_router
from fastapi import FastAPI
from sqladmin import Admin, BaseView

from SQLAdmin.admin_broadcast import BroadcastAdmin
from SQLAdmin.admin_buttons import ButtonAdmin
from SQLAdmin.admin_dashboard import DashboardAdmin
from SQLAdmin.admin_files import FileAdmin
from SQLAdmin.admin_groups import GroupAdmin
from SQLAdmin.admin_guests import GuestAdmin
from SQLAdmin.admin_logs import UserLogsAdmin, AdminLogsAdmin
from SQLAdmin.admin_medals import MedalAdmin, UserMedalAdmin
from SQLAdmin.admin_moderators import ModeratorAdmin
from SQLAdmin.admin_motives import MotiveAdmin
from SQLAdmin.admin_users import UserAdmin
from SQLAdmin.admin_users_deleted import UsDeletedAdmin
from SQLAdmin.authentication import AdminAuth
from SQLAdmin.economy_views import (
    OrganizationAdmin,
    DonationAdmin,
    CoinTransactionAdmin,
    SocialActionAdmin,
)
from SQLAdmin.model_view import MyModelView
from api.auth import auth_router
from api.router import api_router
from api.vk_callback import vk_callback_router
from config import config
from config.config import settings
from database.storage import StorageProtocol
from services.auth import AuthService
from services.economy import EconomyService


async def uvi(engine, storage: StorageProtocol, site_conn):
    """
    Единый веб-сервер (FastAPI + API + SQLAdmin).
    engine: AsyncEngine из config
    storage: Единый фасад данных StorageProtocol
    """
    site = FastAPI(title="Volunteer 2D Platform API")
    site.state.storage = storage
    site.state.economy = EconomyService(storage)

    auth_service = AuthService(
        jwt_secret=getattr(settings, "JWT_SECRET", "change-me-in-env-secret-key"),
        tg_bot_token=getattr(settings, "BOT_TOKEN", None),
    )
    site.state.auth = auth_service
    config.auth_service = auth_service

    # 1. Регистрируем API-роуты (/api/v1/...) до админки
    site.include_router(api_router)
    site.include_router(vk_callback_router)
    site.include_router(auth_router)
    site.include_router(world_router)

    os.makedirs("webapp", exist_ok=True)
    site.mount("/game", StaticFiles(directory="webapp", html=True), name="webapp")

    # 2. Монтируем SQLAdmin на /admin
    au = AdminAuth(secret_key="a682")
    admin = Admin(
        app=site,
        engine=engine,
        base_url="/admin",
        title="Управление Ботом",
        templates_dir="SQLAdmin/templates",
        authentication_backend=au,
    )

    setattr(BaseView, "storage", storage)
    setattr(MyModelView, "storage", storage)

    admin.add_view(DashboardAdmin)
    admin.add_view(UserAdmin)
    admin.add_view(ButtonAdmin)
    admin.add_view(GroupAdmin)
    admin.add_view(FileAdmin)
    admin.add_view(GuestAdmin)
    admin.add_view(MotiveAdmin)
    admin.add_view(ModeratorAdmin)
    admin.add_view(BroadcastAdmin)
    admin.add_view(UserLogsAdmin)
    admin.add_view(AdminLogsAdmin)
    admin.add_view(MedalAdmin)
    admin.add_view(UserMedalAdmin)

    # Раздел экономики и 2D-платформы
    admin.add_view(OrganizationAdmin)
    admin.add_view(DonationAdmin)
    admin.add_view(CoinTransactionAdmin)
    admin.add_view(SocialActionAdmin)

    setattr(UsDeletedAdmin, "identity", "deleted")
    admin.add_view(UsDeletedAdmin)

    config_uvi = uvicorn.Config(
        app=site,
        log_level="warning",
        host=site_conn.host,
        port=site_conn.port,
    )
    server = uvicorn.Server(config_uvi)

    await server.serve()

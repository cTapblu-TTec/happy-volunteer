import logging
import asyncio

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramNetworkError

from database.storage import StorageProtocol
from tg_bot.handlers import h_general, h_bot_menu, h_guest, h_separation, h_user_settings
from tg_bot.handlers.admin_commands import ah_commands, ah_statistic, ah_change_file
from tg_bot.handlers.admin_menu import ham_echo, ham_buttons, ham_moderators, ham_users, ham_menu_state, ham_settings, \
    ham_groups, ham_gr_vs_batt, ham_files
from tg_bot.middleware.mid import RoleMiddleware, EventMiddleware
from utils.bot_utils import set_default_commands, on_startup_notify
from utils.menu_admin_utils import delete_loue_level_menu

logger = logging.getLogger(__name__)


async def check_tg_available(bot: Bot, timeout: float = 5.0) -> bool:
    """Проверяет доступность Telegram API с коротким таймаутом."""
    try:
        me = await asyncio.wait_for(bot.get_me(), timeout=timeout)
        logger.info(f"✅ Telegram API доступен. Бот: @{me.username}")
        return True
    except (asyncio.TimeoutError, TelegramNetworkError, Exception) as e:
        logger.warning(f"⚠️ Telegram API недоступен ({type(e).__name__}: {e}). Запуск TG-бота пропущен.")
        return False


async def run_tg_polling_safe(bot: Bot, dp: Dispatcher, storage: StorageProtocol):
    """Безопасный запуск поллинга TG: не роняет приложение при сбоях сети."""
    try:
        await dp.start_polling(
            bot,
            storage=storage,
            allowed_updates=dp.resolve_used_update_types(),
            handle_signals=False
        )
    except asyncio.CancelledError:
        logger.info("🛑 Поллинг Telegram остановлен.")
    except Exception as e:
        logger.error(f"🔥 Критический сбой поллинга Telegram (VK и админка продолжают работу): {e}", exc_info=True)


async def tuning_aiogram(bot: Bot, storage: StorageProtocol, admins: list[int]):
    """Настройка и запуск Dispatcher."""
    await bot.delete_webhook(drop_pending_updates=True)

    await on_startup(storage, admins)

    dp = Dispatcher()
    dp["storage"] = storage
    dp["admins"] = admins

    include_middleware(dp)
    include_routers(dp)

    logger.info("Dispatcher успешно настроен и готов к работе.")
    return dp


def include_routers(dp: Dispatcher):
    dp.include_routers(
        h_guest.router,
        h_general.router,
        h_bot_menu.router,
        h_user_settings.router,
        h_separation.router,

        ham_menu_state.router,
        ham_settings.router,
        ham_users.router,
        ham_buttons.router,
        ham_groups.router,
        ham_gr_vs_batt.router,
        ham_files.router,
        ham_moderators.router,

        ah_statistic.router,
        ah_change_file.router,
        ah_commands.router,

        ham_echo.router
    )


def include_middleware(dp: Dispatcher):
    """Подключение Middleware."""
    dp.message.outer_middleware(RoleMiddleware())
    dp.callback_query.outer_middleware(RoleMiddleware())

    dp.message.middleware(EventMiddleware())
    dp.callback_query.middleware(EventMiddleware())


async def on_startup(storage: StorageProtocol, admins: list[int]):
    """Логика, выполняемая ПЕРЕД запуском поллинга."""
    await set_default_commands(storage)
    await on_startup_notify()

    staff_ids = set(admins) | storage.get_moderator_tg_ids()

    for staff_id in staff_ids:
        try:
            chat_data = await storage.get_adm_chat(staff_id)
            if chat_data:
                await delete_loue_level_menu(chat=chat_data, type_menu='id_msg_lvl1')
        except Exception as e:
            logger.warning(f"Не удалось очистить меню для {staff_id}: {e}")

    logger.info("Стартовые процедуры завершены.")
import logging

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import config
from database.models import User, Moderator
from database.storage import StorageProtocol
from utils.admin_utils import get_public_ip
from utils.menu_admin_utils import create_system_kb, create_level_menu

logger = logging.getLogger(__name__)
router = Router(name="adm_main_settings")


async def build_admin_main_kb(moder: Moderator | None = None) -> InlineKeyboardMarkup:
    """Формирует клавиатуру админки с учетом прав доступа модератора."""
    builder = InlineKeyboardBuilder()

    settings_map = {
        'Настройка кнопок': 'access_to_buttons_tools',
        'Настройка пользователей': 'access_to_users_tools',
        'Настройка групп кнопок': 'access_to_groups_tools',
        'Добавление кнопок в группы': 'access_to_groups_tools',
        'Настройка файлов': 'access_to_files_tools',
    }

    for text, attr in settings_map.items():
        if moder is None or getattr(moder, attr, False):
            builder.row(InlineKeyboardButton(text=text, callback_data=text))
    if moder is None:
        builder.row(InlineKeyboardButton(text='Настройка модераторов', callback_data='Настройка модераторов'))

    return builder.as_markup()


@router.message(F.text == 'Админка')
async def admin_panel_start(message: Message, state: FSMContext, storage: StorageProtocol, user: User):
    """Вход в меню управления ботом."""
    await state.clear()
    chat_id = message.chat.id

    if user.role == 'moderator':
        moder_data = await storage.get_moderator(user.id)
        keyboard = await build_admin_main_kb(moder_data)
        welcome_text = "🔐 <b>Панель модератора</b>\nДоступные вам инструменты:"
    else:
        keyboard = await build_admin_main_kb()

        ip = await get_public_ip()
        port = config.settings.site.port

        if ip:
            web_link = f"<a href='http://{ip}:{port}'>http://{ip}:{port}/admin</a>"
            ip_status = f"<code>{ip}</code>"
        else:
            web_link = "<i>(недоступно без внешнего IP)</i>"
            ip_status = "⚠️ не определен"

        welcome_text = (
            f"🛠 <b>Панель администратора</b>\n\n"
            f"🌐 Внешний IP: {ip_status}\n"
            f"🔗 Веб-интерфейс: {web_link}"
        )

    chat_cfg = await storage.get_adm_chat(chat_id)

    await create_system_kb(chat=chat_cfg, mode='back', text="🔙 Вы вернулись в главное меню")
    await create_level_menu(
        chat=chat_cfg,
        type_menu='id_msg_lvl1',
        text=welcome_text,
        keyboard=keyboard
    )

    await storage.save_adm_chat(chat_cfg)

    logger.info(f"Пользователь {user.name} (ID: {user.tg_id}) вошел в Админку")




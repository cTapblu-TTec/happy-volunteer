from SQLAdmin.model_view import MyModelView
from database.models import Moderator


class ModeratorAdmin(MyModelView, model=Moderator):
    """Представление для управления правами модераторов."""

    # Разрешения
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True  # Включили для удобства аудита прав

    # Названия колонок (Labels)
    column_labels = {
        Moderator.user_id: "ID Пользователя",
        Moderator.user: "Связанный профиль",
        Moderator.access_to_buttons_tools: '⚙️ Кнопки',
        Moderator.access_to_files_tools: '📁 Файлы',
        Moderator.access_to_groups_tools: "🧱 Группы",
        Moderator.access_to_users_tools: "👥 Пользователи",
        Moderator.access_to_state_tools: "📊 Мониторинг"
    }

    # Метаданные для боковой панели
    name = "Модератор"
    name_plural = "Модераторы"
    icon = "fa-solid fa-user-shield"  # Иконка щита для модераторов
    page_size = 25

    # Страница списка (основная таблица)
    # Выводим сразу все галочки доступа в таблицу
    column_list = [
        Moderator.user,
        Moderator.access_to_buttons_tools,
        Moderator.access_to_files_tools,
        Moderator.access_to_groups_tools,
        Moderator.access_to_users_tools,
        Moderator.access_to_state_tools
    ]

    # Поиск по имени связанного пользователя
    column_searchable_list = ["user.name", "user.tg_id"]

    # Страница подробных сведений (Details)
    column_details_list = [
        Moderator.user_id,
        Moderator.user,
        Moderator.access_to_buttons_tools,
        Moderator.access_to_files_tools,
        Moderator.access_to_groups_tools,
        Moderator.access_to_users_tools,
        Moderator.access_to_state_tools
    ]

    # Форма создания/редактирования
    form_columns = [
        Moderator.user,
        Moderator.access_to_buttons_tools,
        Moderator.access_to_files_tools,
        Moderator.access_to_groups_tools,
        Moderator.access_to_users_tools,
        Moderator.access_to_state_tools
    ]

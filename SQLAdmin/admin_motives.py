from SQLAdmin.model_view import MyModelView
from database.models import Motive


class MotiveAdmin(MyModelView, model=Motive):
    """Представление для управления справочником целей сбора (мотивов)."""

    # Разрешения
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True  # Включаем экспорт для отчетности

    # Названия колонок (Labels)
    column_labels = {
        Motive.id: 'ID',
        Motive.name: "Название цели"
    }

    # Метаданные для боковой панели
    name = "Цель сбора"
    name_plural = "Цели сбора"
    icon = "fa-solid fa-bullseye"  # Иконка мишени для целей
    page_size = 25

    # Страница списка
    column_list = [Motive.id, Motive.name]
    column_searchable_list = [Motive.name]
    column_sortable_list = [Motive.id, Motive.name]
    column_default_sort = "id"

    # Страница подробных сведений (Details)
    column_details_list = [Motive.id, Motive.name]

    # Форма создания/редактирования
    form_columns = [Motive.name]

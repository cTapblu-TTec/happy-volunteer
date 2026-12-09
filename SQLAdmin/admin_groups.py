from SQLAdmin.model_view import MyModelView
from database.models import Group


class GroupAdmin(MyModelView, model=Group):
    #    Разрешения
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True  # Включаем экспорт для удобства выгрузки структуры

    #    Метаданные (Визуал в боковой панели)
    name = "Группа кнопок"
    name_plural = "Группы кнопок"
    icon = "fa-solid fa-layer-group"  # Иконка слоев для групп
    page_size = 25

    #    Названия колонок (Labels)
    column_labels = {
        Group.id: 'ID',
        Group.name: "Название группы",
        # Используем allowed_users из нашей обновленной модели
        Group.allowed_users: 'Доступ (юзеры)',
        Group.en_name: 'Команда (en)',
        Group.specification: "Описание (спецификация)",
        Group.hidden: 'Скрытая группа'
    }

    #    Страница списка (основная таблица)
    column_list = [Group.name, Group.en_name, Group.hidden]
    column_searchable_list = [Group.name, Group.en_name]
    column_sortable_list = [Group.name]
    column_default_sort = "name"

    #    Страница сведений (Details)
    column_details_list = [
        Group.id, Group.name, Group.en_name,
        Group.allowed_users, Group.hidden, Group.specification
    ]

    #    Форма создания/редактирования
    form_columns = [
        Group.name,
        Group.en_name,
        Group.allowed_users,
        Group.hidden,
        Group.specification
    ]

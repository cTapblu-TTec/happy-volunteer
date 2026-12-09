from SQLAdmin.model_view import MyModelView
from database.models import Button


class ButtonAdmin(MyModelView, model=Button):
    # Разрешения
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True  # Можно включить для выгрузки списка кнопок в Excel/CSV
    save_as = True

    # Общее (Названия колонок)
    column_labels = {
        Button.id: 'ID',
        Button.name: "Имя кнопки",
        Button.allowed_users: 'Доступ (юзеры)',  # Используем новое имя из модели
        Button.hidden: 'Скрытая',
        Button.group_buttons: 'Группы',
        Button.work_file: 'Файл ссылок',
        Button.num_block: 'Текущий № блока',
        Button.size_blok: 'Строк в блоке',
        Button.motive: 'Цель сбора',
        Button.name_block: 'Префикс блока',
        Button.shablon_file: 'Файл шаблона',
        Button.active: 'Активна',
        Button.sort: 'Порядок',
        Button.specification: "Описание",
        Button.statistical: "В статистику"
    }

    # Метаданные
    name = "Кнопка"
    name_plural = "Кнопки"
    page_size = 25
    icon = "fa-solid fa-toggle-on"

    # Страница списка (основная таблица)
    column_list = [
        Button.name,
        Button.group_buttons,
        Button.active,
        Button.num_block,
        Button.statistical
    ]
    column_searchable_list = [Button.name]
    column_sortable_list = [Button.name, Button.sort, Button.num_block]
    column_default_sort = [("sort", False), ("name", False)]  # Сначала по порядку, потом по имени

    # Страница подробных сведений
    column_details_list = [
        Button.id, Button.name, Button.active, Button.motive, Button.statistical,
        Button.group_buttons, Button.work_file, Button.shablon_file,
        Button.size_blok, Button.num_block, Button.name_block,
        Button.sort, Button.specification, Button.allowed_users, Button.hidden
    ]

    # Форма создания/редактирования
    form_columns = [
        Button.name, Button.active, Button.motive, Button.statistical,
        Button.group_buttons, Button.work_file, Button.shablon_file,
        Button.size_blok, Button.num_block, Button.name_block,
        Button.sort, Button.specification, Button.allowed_users, Button.hidden
    ]

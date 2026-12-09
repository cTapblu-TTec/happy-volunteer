from SQLAdmin.model_view import MyModelView
from database.models import Medal, UserMedal


class MedalAdmin(MyModelView, model=Medal):
    name = "Правило медали"
    name_plural = "Медали (правила)"
    icon = "fa-solid fa-medal"
    page_size = 25

    column_labels = {
        Medal.id: "ID",
        Medal.code: "Системный код",
        Medal.name: "Название",
        Medal.category: "Категория",
        Medal.threshold: "Порог срабатывания",
        Medal.description: "Описание",
        Medal.active: "Активна",
    }

    column_list = [Medal.name, Medal.category, Medal.threshold, Medal.active, Medal.description]
    column_searchable_list = [Medal.name, Medal.code]
    form_columns = [Medal.code, Medal.name, Medal.category, Medal.threshold, Medal.description, Medal.active]


class UserMedalAdmin(MyModelView, model=UserMedal):
    name = "Награда волонтера"
    name_plural = "Выданные медали"
    icon = "fa-solid fa-trophy"
    page_size = 50

    column_labels = {
        UserMedal.id: "ID",
        UserMedal.user: "Волонтер",
        UserMedal.medal: "Медаль",
        UserMedal.awarded_at: "Дата выдачи",
        UserMedal.comment: "Комментарий",
    }

    column_list = [UserMedal.user, UserMedal.medal, UserMedal.awarded_at, UserMedal.comment]
    column_default_sort = [("awarded_at", True)]
    column_formatters = {
        UserMedal.awarded_at: lambda m, a: m.awarded_at.strftime("%d.%m.%Y %H:%M") if m.awarded_at else "—"
    }
    form_columns = [UserMedal.user, UserMedal.medal, UserMedal.comment]

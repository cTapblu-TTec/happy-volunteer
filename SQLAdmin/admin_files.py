import logging
import os
from contextlib import suppress

from markupsafe import Markup
from starlette.datastructures import UploadFile
from starlette.requests import Request
from wtforms import FileField

from SQLAdmin.model_view import MyModelView
from database.models import File
from database.storage import StorageProtocol
from utils.files_utils import DIR_FILES, get_len_file

logger = logging.getLogger(__name__)

File.upload_file = property(lambda self: None)


class FileAdmin(MyModelView, model=File):
    storage: StorageProtocol

    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True

    column_labels = {
        File.id: 'ID',
        File.name: "Имя файла",
        File.num_line: 'Текущая строка (позиция)',
        File.length: 'Всего строк',
        File.id_in_tg_id: 'ID в таблице кэша TG',
        File.vk_id_for_files: 'ID файла в VK'
    }

    name = "Файл"
    name_plural = "Файлы"
    icon = "fa-solid fa-file-code"
    page_size = 25

    column_list = [File.name, File.num_line, File.length]
    column_searchable_list = [File.name]
    column_sortable_list = [File.name, File.num_line, File.length]
    column_default_sort = "name"

    column_details_list = [
        File.id, File.name, File.num_line, File.length, File.id_in_tg_id, File.vk_id_for_files
    ]

    form_columns = [File.name, File.num_line]

    async def scaffold_form(self, rules=None):
        """Добавляем поле загрузки файла и подсказки только из существующих файлов."""
        form_class = await super().scaffold_form(rules)
        form_class.upload_file = FileField("Загрузить .txt файл (UTF-8)")

        if hasattr(form_class, "name"):
            form_class.name.kwargs["validators"] = []
            all_files = await self.storage.get_all_files() if self.storage else []
            files_list = sorted(f.name for f in all_files)
            options_html = "".join(f'<option value="{fn}">' for fn in files_list)

            def render_name_with_datalist(field, **kwargs):
                kwargs["list"] = "existing-files-list"
                kwargs["autocomplete"] = "off"
                kwargs["placeholder"] = "Оставьте пустым или выберите из списка"
                html_input = field.__class__.widget(field, **kwargs)
                return Markup(f'{html_input}<datalist id="existing-files-list">{options_html}</datalist>')

            form_class.name.kwargs["widget"] = render_name_with_datalist

        return form_class

    async def insert_model(self, request: Request, data: dict) -> File:
        """Если при создании загружен файл с существующим именем — обновляем его вместо ошибки дубликата."""
        file_name = (data.get("name") or "").strip()
        if not file_name:
            upload: UploadFile | None = data.get("upload_file")
            if upload and getattr(upload, "filename", ""):
                file_name = os.path.basename(upload.filename)
                data["name"] = file_name

        if file_name and self.storage:
            existing_file = await self.storage.get_file(file_name)
            if existing_file and existing_file.id:
                return await self.update_model(request, str(existing_file.id), data)

        return await super().insert_model(request, data)

    async def on_model_change(self, data: dict, model: File, is_created: bool, request: Request) -> None:
        upload: UploadFile | None = data.pop("upload_file", None)
        await super().on_model_change(data, model, is_created, request)
        has_file = bool(upload and getattr(upload, "filename", ""))

        file_name = (data.get("name") or "").strip()
        if not file_name and has_file:
            file_name = os.path.basename(upload.filename)
            data["name"] = file_name
            model.name = file_name

        if not file_name:
            raise ValueError("Укажите имя файла или прикрепите .txt файл.")

        if not file_name.endswith(".txt"):
            raise ValueError("Поддерживаются только текстовые файлы в формате .txt")

        if has_file:
            raw_bytes = await upload.read()
            if not raw_bytes:
                raise ValueError("Загруженный файл пуст.")

            try:
                raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                raise ValueError("Ошибка кодировки! Сохраните файл в UTF-8 и загрузите снова.")

            os.makedirs(DIR_FILES, exist_ok=True)
            path = os.path.join(DIR_FILES, file_name)
            old_path = f"{path}_old.txt"

            if os.path.exists(path):
                os.replace(path, old_path)

            try:
                with open(path, "wb") as f:
                    f.write(raw_bytes)

                length = await get_len_file(file_name)
                if length == 0:
                    raise ValueError("В файле 0 строк.")

                raw_line = data.get("num_line")
                target_line = int(raw_line) if raw_line not in (None, "") else 0

                data["length"] = length
                data["num_line"] = target_line
                model.length = length
                model.num_line = target_line

                with suppress(FileNotFoundError):
                    os.remove(old_path)

                logger.info(f"Файл {file_name} загружен/обновлен через SQLAdmin (строк: {length})")
            except Exception:
                if os.path.exists(old_path):
                    os.replace(old_path, path)
                raise
        else:
            if is_created:
                raise ValueError("При создании новой записи необходимо прикрепить .txt файл.")
            if not model.length:
                length = await get_len_file(file_name)
                data["length"] = length
                model.length = length

    async def after_model_change(self, data: dict, model: File, is_created: bool, request: Request) -> None:
        if self.storage and model.name:
            self.storage.invalidate_file_cache(model.name)
        await super().after_model_change(data, model, is_created, request)

    async def on_model_delete(self, model: File, request: Request) -> None:
        if not model.name:
            return

        path = os.path.join(DIR_FILES, model.name)
        with suppress(FileNotFoundError):
            os.remove(path)

        if self.storage:
            await self.storage.delete_file(model.name)
        logger.info(f"Файл {model.name} удален через SQLAdmin")



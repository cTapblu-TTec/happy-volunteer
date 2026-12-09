import logging
import os
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class PartFile:
    text: list[str]
    starting_point: int
    all_length: int
    part_length: int


# Кэш файлов в памяти
cached_files: Dict[str, PartFile] = {}


async def open_file(file_name: str, num_line: int = 0) -> Optional[PartFile]:
    """Ленивая загрузка частей файла в память."""
    path = f'dir_files/{file_name}'

    # Проверяем, нужно ли перечитать файл
    need_reload = (
            file_name not in cached_files or
            num_line < cached_files[file_name].starting_point or
            num_line + 50 > cached_files[file_name].starting_point + cached_files[file_name].part_length
    )

    if need_reload:
        if not os.path.exists(path):
            logger.error(f"Файл {path} не найден")
            return None

        try:
            with open(path, "r", encoding='utf-8') as f:
                all_lines = f.readlines()
        except Exception as e:
            logger.error(f"Ошибка чтения {file_name}: {e}")
            return None

        length = len(all_lines)
        # Берем кусок с запасом (минимум 5000 строк)
        chunk_size = 5000 if length - num_line > 6000 else length - num_line
        text_chunk = all_lines[num_line: num_line + chunk_size]

        # Ограничиваем кэш (удаляем самый старый файл, если их больше 10)
        if len(cached_files) >= 10:
            cached_files.pop(next(iter(cached_files)))

        cached_files[file_name] = PartFile(
            text=text_chunk,
            starting_point=num_line,
            all_length=length,
            part_length=len(text_chunk)
        )

    return cached_files[file_name]


async def get_link_list(file_name: str, num_line: int = 0, size_blok: int = 3) -> Tuple[str, int]:
    """Получение списка строк (ссылок) из файла."""
    file_obj = await open_file(file_name, num_line)
    if not file_obj:
        return 'Ошибка: файл не читается', num_line

    result_links = []
    current_idx = num_line

    for _ in range(size_blok or 3):
        if current_idx >= file_obj.all_length:
            result_links.append('⚠️ Список исчерпан')
            break

        # Индекс в текущем куске памяти
        local_idx = current_idx - file_obj.starting_point
        if 0 <= local_idx < len(file_obj.text):
            result_links.append(file_obj.text[local_idx].strip())

        current_idx += 1

    return "\n".join(result_links), current_idx

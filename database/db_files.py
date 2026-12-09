import logging

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import File

logger = logging.getLogger(__name__)


async def wr_buf(session: AsyncSession, upd_files: dict[str, File]):
    """Массовое обновление файлов из буфера с гарантированным поиском ID."""
    try:
        for file_obj in upd_files.values():
            # 1. Если ID нет, пробуем найти его в базе по уникальному имени
            if not file_obj.id:
                stmt = select(File.id).filter_by(name=file_obj.name)
                result = await session.execute(stmt)
                existing_id = result.scalar_one_or_none()
                if existing_id:
                    file_obj.id = existing_id  # Подставляем ID, теперь merge сделает UPDATE

            # 2. Теперь merge точно поймет, что это существующая запись
            await session.merge(file_obj)

        await session.flush()
    except Exception as e:
        logger.error(f"Ошибка при массовом обновлении файлов в БД: {e}")
        raise


async def get_all(session: AsyncSession) -> list[File]:
    """Получить список всех файлов."""
    stmt = select(File)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def ubd_file(session: AsyncSession, new_file: File):
    """Обновить файл или создать новый (Upsert)."""
    # 1. Ищем существующий файл по имени
    stmt = select(File).filter_by(name=new_file.name)
    result = await session.execute(stmt)
    existing_file = result.scalars().first()

    if existing_file:
        # 2. Если файл есть, обновляем поля существующего объекта
        existing_file.length = new_file.length
        existing_file.num_line = 0  # Сбрасываем счетчик
        existing_file.id_in_tg_id = new_file.id_in_tg_id
        logger.info(f"Файл '{new_file.name}' обновлен в БД")
    else:
        # 3. Если файла нет, добавляем новый
        session.add(new_file)
        logger.info(f"Файл '{new_file.name}' добавлен как новый")

    await session.flush()


async def get_file(session: AsyncSession, file_name: str) -> File | None:
    """Найти файл по имени."""
    stmt = select(File).filter_by(name=file_name)
    result = await session.execute(stmt)
    return result.scalars().first()


async def delete_file(session: AsyncSession, file_name: str) -> bool:
    # Мы создаем запрос на удаление по условию (имя кнопки)
    stmt = delete(File).where(File.name == file_name)
    await session.execute(stmt)
    await session.flush()
    return True

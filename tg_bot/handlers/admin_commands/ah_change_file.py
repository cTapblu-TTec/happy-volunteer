import logging
import os

from aiogram import Router, F, types
from aiogram import html
from aiogram.types import FSInputFile

from database.storage import StorageProtocol
from tg_bot.filters.moder_filters import FilterModerAcces
from utils.files_utils import download_sended_file
from utils.log import log

logger = logging.getLogger(__name__)
router = Router(name="adm_file_upload")


@router.message(
    FilterModerAcces('access_to_files_tools'),
    F.document
)
async def admin_upload_new_file(message: types.Message, storage: StorageProtocol):
    """Хендлер замены файла при отправке документа админом."""
    doc = message.document
    file_name = doc.file_name

    old_file_obj = await storage.get_file(file_name)
    if not old_file_obj:
        all_files = await storage.get_all_files()
        available = ", ".join(f.name for f in all_files)
        await message.answer(
            f"❌ <b>Неверное имя файла!</b>\n"
            f"Бот ожидает один из этих файлов:\n<code>{available}</code>",
            parse_mode="HTML"
        )
        return

    if not file_name.endswith('.txt'):
        await message.answer("⚠️ Бот принимает только текстовые файлы в формате <b>.txt</b>")
        return

    old_line = old_file_obj.num_line

    try:
        file_path = os.path.join('dir_files', file_name)
        if os.path.exists(file_path):
            await message.reply_document(
                document=FSInputFile(file_path),
                caption=f"📦 Старая версия файла <code>{file_name}</code>\n"
                        f"Использовано строк: <b>{old_line}</b>",
                parse_mode="HTML"
            )
    except Exception as e:
        logger.warning(f"Не удалось отправить старый файл {file_name}: {e}")

    reply_text, is_ok = await download_sended_file(
        tg_file_id=doc.file_id,
        file_name=file_name,
        storage=storage
    )

    if is_ok:
        rollback_cmd = f"<code>/set {file_name} num_line {old_line}</code>"

        await message.answer(
            f"✅ <b>Файл {file_name} успешно заменен!</b>\n\n"
            f"Счетчик строк сброшен в 0.\n"
            f"Если нужно вернуть позицию:\n{rollback_cmd}",
            parse_mode="HTML"
        )

        await log.write(
            f"Admin: Заменен файл {file_name}. Старый счетчик: {old_line}",
            user=message.from_user.username or f"ID:{message.from_user.id}"
        )
    else:
        await message.answer(f"<b>Ошибка загрузки:</b>\n<code>{html.quote(str(reply_text))}</code>")




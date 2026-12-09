import logging
import random

from openai import AsyncOpenAI  # Используем асинхронный клиент

from config.config import settings
from general_work.get_text import open_file

logger = logging.getLogger(__name__)

yandex = settings.yandex

client = AsyncOpenAI(
    api_key=yandex.api_key,
    base_url="https://ai.api.cloud.yandex.net/v1",
)

FOLDER_ID = yandex.folder


async def get_ai_template(file_template: str, child_name='') -> str:
    """Генерация уникального текста через ИИ на основе базы шаблонов."""
    if child_name:
        child_name = f'по имени {child_name}'
    else:
        child_name = 'без имени'

    # 1. Читаем ваши файлы (используем вашу функцию open_file)
    file_obj = await open_file(file_template)
    if not file_obj or not file_obj.text:
        return "Ошибка чтения файла"

    templates = [t.strip() for t in file_obj.text if t.strip()]
    if not templates:
        return "Ошибка: файл шаблонов пуст"

    # 2. Выбираем 3 случайных примера для контекста (few-shot)
    # Если шаблонов мало, берем сколько есть
    num_samples = min(len(templates), 3)
    examples = random.sample(templates, num_samples)
    # Формируем блок примеров для ИИ
    examples_str = "\n".join([f"Пример {i + 1}: {text}" for i, text in enumerate(examples)])

    # 3. Запрос к ИИ для «переупаковки» текста
    try:
        response = await client.responses.create(
            model=f"gpt://{FOLDER_ID}/yandexgpt-lite",
            input=f"Вот примеры сообщений, которые мы обычно отправляем:\n"
                  f"{examples_str}\n\n"
                  f"Задание: Напиши новое, уникальное сообщение для ребенка {child_name}.",
            temperature=0.7
        )

        new_text = response.output[0].content[0].text.strip()
    except Exception as e:
        logger.error(f"Ошибка ИИ: {e}")
        new_text = examples[0]  # Фолбэк на оригинал при ошибке
    return new_text

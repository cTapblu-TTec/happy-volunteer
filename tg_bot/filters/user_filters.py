from aiogram.filters import Filter
from aiogram.types import Message, CallbackQuery

from database.models import User
from database.storage import StorageProtocol


class FilterForGeneral(Filter):
    """
    Фильтр для обычной выдачи.
    Срабатывает, если кнопка существует в базе и не требует выбора количества
    (или количество уже указано через ' Х').
    """

    async def __call__(self, event: Message | CallbackQuery, storage: StorageProtocol) -> bool:
        text = event.text if isinstance(event, Message) else event.data
        if not text:
            return False

        button_name = text
        if ' Х' in text:
            parts = text.rsplit(' Х', 1)
            if parts[1].isdigit() and 1 <= int(parts[1]) <= 10:
                button_name = parts[0]

        button = await storage.get_button(button_name)
        return button is not None


class FilterForAskHowManyBlocks(Filter):
    """
    Фильтр-перехватчик.
    Срабатывает, если у пользователя включен режим 'Много блоков'
    и он нажал на активную кнопку без указания количества.
    """

    async def __call__(self, message: Message, storage: StorageProtocol, user: User) -> bool:
        button_name = message.text
        if not button_name:
            return False

        button = await storage.get_button(button_name)

        if button and button.active and user.use_many_blocks:
            return ' Х' not in button_name

        return False


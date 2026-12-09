from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message


class FCMisNoneFilter(Filter):
    """
    Фильтр пропускает сообщение, если FSM состояние пользователя пустое.
    Используется для 'эхо-хендлеров', чтобы ловить случайные сообщения в меню.
    """

    async def __call__(self, message: Message, state: FSMContext) -> bool:
        current_state = await state.get_state()
        return current_state is None

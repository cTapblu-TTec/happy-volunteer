from vkbottle import Keyboard, KeyboardButtonColor, Text, Callback

def get_vk_reply_kb(rows: list[list[str]]) -> str:
    """Аналог get_reply_kb для ВК (основная клавиатура под полем ввода)."""
    kb = Keyboard(one_time=False, inline=False)
    for idx, row in enumerate(rows):
        if idx > 0:
            kb.row()
        for btn_text in row[:5]:  # В ВК максимум 5 кнопок в ряду
            color = KeyboardButtonColor.PRIMARY if btn_text in ('Выбор группы кнопок', 'Мои настройки') else KeyboardButtonColor.SECONDARY
            kb.add(Text(btn_text[:40]), color=color)  # Лимит ВК — 40 символов
    return kb.get_json()

def get_vk_inline_kb(rows: list[list[tuple[str, dict]]]) -> str:
    """Инлайн-клавиатура для ВК. Принимает [[('Текст', {'cmd': '...', ...})]]."""
    kb = Keyboard(inline=True)
    for idx, row in enumerate(rows):
        if idx > 0:
            kb.row()
        for label, payload in row[:5]:
            kb.add(Callback(label[:40], payload=payload))
    return kb.get_json()

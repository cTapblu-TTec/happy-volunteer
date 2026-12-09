# Состояния ожидания ввода текста в ВК: vk_id -> 'stat_name' | 'child_name'
vk_input_states: dict[int, str] = {}

from vk_bot.vk_handlers.settings import bp as settings_bp
from vk_bot.vk_handlers.menu_and_buttons import bp as menu_bp
from vk_bot.vk_handlers.callbacks import bp as callbacks_bp

# Порядок важен: сначала проверяем настройки и ожидание ввода, затем меню/кнопки, затем колбэки
bps = [settings_bp, menu_bp, callbacks_bp]

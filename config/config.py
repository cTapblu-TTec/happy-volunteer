import logging
from types import SimpleNamespace
from typing import List

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine


class Settings(BaseSettings):
    # Данные бота
    BOT_TOKEN: str | None = None
    ADMINS: str  # В .env: 12345,67890
    LOG_CHAT: int
    ADMIN_LOG_CHAT: int

    VK_TOKEN: str | None = None
    VK_GROUP_ID: int | None = None  # Полезно для работы с клавиатурами и загрузкой файлов
    VK_SERVICE_TOKEN: str | None = None

    # Данные БД
    DB_HOST: str
    DB_PORT: int
    DB_USER: str
    DB_PASS: str
    DB_NAME: str

    # Данные сайта
    SITE_HOST: str
    SITE_PORT: int

    # Данные ИИ
    YANDEX_CLOUD_MODEL: str
    YANDEX_CLOUD_FOLDER: str
    YANDEX_CLOUD_API_KEY: str

    @property
    def db_url(self) -> str:
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASS}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    @property
    def admins_list(self) -> List[int]:
        return [int(admin.strip()) for admin in self.ADMINS.split(',') if admin.strip()]

    @property
    def site(self):
        # Создаем "летучий" объект с нужными атрибутами
        return SimpleNamespace(host=self.SITE_HOST, port=self.SITE_PORT)

    @property
    def yandex(self):
        # Создаем "летучий" объект с нужными атрибутами
        return SimpleNamespace(model=self.YANDEX_CLOUD_MODEL,
                               folder=self.YANDEX_CLOUD_FOLDER,
                               api_key=self.YANDEX_CLOUD_API_KEY)

    # Настройки Pydantic v2
    model_config = SettingsConfigDict(
        env_file='config/.env',
        env_file_encoding='utf-8',
        extra='ignore'  # Игнорировать лишние переменные в .env
    )


# Инициализируем настройки сразу
settings = Settings()


def logging_set_config():
    """Настройка логирования: INFO в консоль, ERROR в файл."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
        handlers=[
            logging.StreamHandler(),  # Вывод в консоль
            logging.FileHandler('log_system.txt', encoding='utf-8')  # Вывод в файл
        ]
    )
    # Понижаем уровень шума от библиотек
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("aiogram.event").setLevel(logging.WARNING)


def async_engine() -> AsyncEngine:
    """Создание асинхронного движка SQLAlchemy с защитой от разрыва соединений."""
    return create_async_engine(
        url=settings.db_url,
        echo=False,  # Включай True только при локальной отладке запросов
        pool_size=10,
        max_overflow=20,
        pool_recycle=3600,  # Пересоздавать соединение каждый час
        pool_pre_ping=True  # Проверять живо ли соединение перед запросом
    )


# Создаем объект бота с глобальным ParseMode
bot = (
    Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    if settings.BOT_TOKEN
    else None
)

vk_api = None
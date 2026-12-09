import os

from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request


class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = form.get("username")
        password = form.get("password")

        # 1. Загружаем учетку из переменных окружения (или оставляем константы, но не в коде)
        # В идеале здесь должен быть запрос к БД: user = await self.db.get_admin(username)
        admin_user = os.getenv("ADMIN_USER", "gamania")
        admin_pass = os.getenv("ADMIN_PASS", "3412")

        if not username or not password:
            return False

        if username == admin_user and password == admin_pass:
            # 2. Генерируем токен (в идеале UUID или JWT)
            # Для начала просто фиксированная строка, но в сессии
            request.session.update({"token": "session_active_token_123"})
            return True

        return False

    async def logout(self, request: Request) -> bool:
        # Очищаем сессию полностью
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        token = request.session.get("token")

        # 3. Проверка токена
        if not token or token != "session_active_token_123":
            return False

        return True

# Создаем экземпляр для подключения к приложению
# auth_backend = AdminAuth(secret_key=os.getenv("SECRET_KEY", "your-secret-key"))

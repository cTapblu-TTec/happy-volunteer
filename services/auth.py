import hashlib
import hmac
import json
import secrets
import time
from typing import Optional, Tuple
from urllib.parse import parse_qsl

import jwt
from pydantic import BaseModel

class TokenPayload(BaseModel):
    user_id: int
    org_id: int
    exp: int

class AuthService:
    """Гибридная авторизация: Telegram WebApp initData + одноразовый код из TG/VK-бота."""

    def __init__(self, jwt_secret: str, tg_bot_token: Optional[str] = None, ttl_seconds: int = 86400 * 7):
        self.jwt_secret = jwt_secret
        self.tg_bot_token = tg_bot_token
        self.ttl_seconds = ttl_seconds
        # In-memory хранилище одноразовых кодов для входа через браузер: code -> (user_id, expires_at)
        self._login_codes: dict[str, Tuple[int, float]] = {}

    def create_access_token(self, user_id: int, org_id: int) -> str:
        payload = {
            "user_id": user_id,
            "org_id": org_id,
            "exp": int(time.time()) + self.ttl_seconds,
        }
        return jwt.encode(payload, self.jwt_secret, algorithm="HS256")

    def verify_access_token(self, token: str) -> Optional[TokenPayload]:
        try:
            data = jwt.decode(token, self.jwt_secret, algorithms=["HS256"])
            return TokenPayload(**data)
        except Exception:
            return None

    def generate_one_time_code(self, user_id: int, ttl_sec: int = 300) -> str:
        """Генерирует 6-значный одноразовый код для входа в браузерную версию игры."""
        now = time.time()
        # Очистка протухших кодов
        self._login_codes = {k: v for k, v in self._login_codes.items() if v[1] > now}

        code = f"{secrets.randbelow(900000) + 100000}"
        self._login_codes[code] = (user_id, now + ttl_sec)
        return code

    def consume_one_time_code(self, code: str) -> Optional[int]:
        """Проверяет и однократно погашает код, возвращая user_id."""
        item = self._login_codes.pop(code.strip(), None)
        if not item:
            return None
        user_id, expires_at = item
        if time.time() > expires_at:
            return None
        return user_id

    def verify_telegram_init_data(self, init_data: str, max_age_sec: int = 86400) -> Optional[int]:
        """Проверяет HMAC-SHA256 подпись Telegram Mini App и возвращает tg_id."""
        if not self.tg_bot_token or not init_data:
            return None

        parsed = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = parsed.pop("hash", None)
        if not received_hash:
            return None

        auth_date = int(parsed.get("auth_date", 0))
        if auth_date and (time.time() - auth_date) > max_age_sec:
            return None

        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
        secret_key = hmac.new(b"WebAppData", self.tg_bot_token.encode(), hashlib.sha256).digest()
        calculated_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

        if not hmac.compare_digest(calculated_hash, received_hash):
            return None

        user_raw = parsed.get("user")
        if not user_raw:
            return None
        user_data = json.loads(user_raw)
        return int(user_data["id"])

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel

from database.models import User
from database.storage import StorageProtocol
from services.auth import AuthService

auth_router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

def get_storage(request: Request) -> StorageProtocol:
    return request.app.state.storage

def get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth

class TgAuthRequest(BaseModel):
    init_data: str

class CodeAuthRequest(BaseModel):
    code: str

class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    org_id: int
    name: str
    coins_balance: int

async def get_current_user(
    authorization: str = Header(..., description="Bearer <token>"),
    storage: StorageProtocol = Depends(get_storage),
    auth: AuthService = Depends(get_auth_service),
) -> User:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Ожидается заголовок Bearer <token>")

    token = authorization.removeprefix("Bearer ").strip()
    payload = auth.verify_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Недействительный или истекший токен")

    user = await storage.get_user(pk=payload.user_id)
    if not user or user.deleted:
        raise HTTPException(status_code=401, detail="Пользователь не найден или заблокирован")
    return user

@auth_router.post("/telegram", response_model=AuthResponse)
async def login_via_telegram(
    body: TgAuthRequest,
    storage: StorageProtocol = Depends(get_storage),
    auth: AuthService = Depends(get_auth_service),
):
    tg_id = auth.verify_telegram_init_data(body.init_data)
    if not tg_id:
        raise HTTPException(status_code=401, detail="Неверная подпись Telegram initData")

    user = await storage.get_user(tg_id=tg_id)
    if not user or user.deleted or user.role == "guest":
        raise HTTPException(status_code=403, detail="Аккаунт не зарегистрирован в боте")

    token = auth.create_access_token(user_id=user.id, org_id=user.org_id)
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        org_id=user.org_id,
        name=user.name or f"User #{user.id}",
        coins_balance=user.coins_balance,
    )

@auth_router.post("/code", response_model=AuthResponse)
async def login_via_one_time_code(
    body: CodeAuthRequest,
    storage: StorageProtocol = Depends(get_storage),
    auth: AuthService = Depends(get_auth_service),
):
    user_id = auth.consume_one_time_code(body.code)
    if not user_id:
        raise HTTPException(status_code=401, detail="Код неверный или истек (действует 5 минут)")

    user = await storage.get_user(pk=user_id)
    if not user or user.deleted or user.role == "guest":
        raise HTTPException(status_code=403, detail="Пользователь не найден")

    token = auth.create_access_token(user_id=user.id, org_id=user.org_id)
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        org_id=user.org_id,
        name=user.name or f"User #{user.id}",
        coins_balance=user.coins_balance,
    )

@auth_router.get("/me")
async def get_me(user: User = Depends(get_current_user)):
    return {
        "user_id": user.id,
        "org_id": user.org_id,
        "name": user.name,
        "rank": user.rank,
        "coins_balance": user.coins_balance,
    }

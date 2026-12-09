from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from database.storage import StorageProtocol
from services.economy import EconomyService

api_router = APIRouter(prefix="/api/v1", tags=["api"])


def get_storage(request: Request) -> StorageProtocol:
    return request.app.state.storage


def get_economy(request: Request) -> EconomyService:
    return request.app.state.economy


class HealthResponse(BaseModel):
    status: str
    service: str


@api_router.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(status="ok", service="volunteer-platform")


@api_router.get("/users/{user_id}/balance")
async def get_user_balance(
    user_id: int,
    storage: StorageProtocol = Depends(get_storage),
):
    user = await storage.get_user(pk=user_id)
    if not user or user.deleted:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    txs = await storage.get_user_transactions(user_id=user.id, limit=10)
    return {
        "user_id": user.id,
        "org_id": user.org_id,
        "coins_balance": user.coins_balance,
        "recent_transactions": [
            {
                "id": tx.id,
                "amount": tx.amount,
                "balance_after": tx.balance_after,
                "reason": tx.reason,
                "description": tx.description,
                "created_at": tx.created_at,
            }
            for tx in txs
        ],
    }


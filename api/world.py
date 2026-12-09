from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from api.auth import get_current_user, get_storage
from database.db_world import calc_plot_coords
from database.models import User
from database.storage import StorageProtocol
from services.auth import AuthService
from services.world_ws import WorldConnectionManager, calc_move_duration_ms

world_router = APIRouter(tags=["world"])
world_manager = WorldConnectionManager()

class WallPostCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)

@world_router.get("/api/v1/world/state")
async def get_world_state(
    user: User = Depends(get_current_user),
    storage: StorageProtocol = Depends(get_storage),
):
    """Возвращает снимок квартала фонда: участки и всех игроков (онлайн + припаркованных)."""
    my_plot, my_state = await storage.get_or_create_player_world_profile(user.id, user.org_id)
    plots, states = await storage.get_org_world_snapshot(user.org_id)
    all_users = {u.id: u for u in await storage.get_all_users()}
    online_ids = world_manager.get_online_user_ids(user.org_id)

    plots_dto = []
    for p in plots:
        hx, hy, px, py = calc_plot_coords(p.plot_index)
        owner = all_users.get(p.user_id)
        plots_dto.append({
            "id": p.id,
            "plot_index": p.plot_index,
            "user_id": p.user_id,
            "owner_name": owner.name if owner else f"User #{p.user_id}",
            "title": p.title,
            "house_x": hx,
            "house_y": hy,
            "park_x": px,
            "park_y": py,
            "decor": p.decor_json or {},
        })

    players_dto = []
    for st in states:
        u = all_users.get(st.user_id)
        if not u:
            continue
        players_dto.append({
            "user_id": st.user_id,
            "name": u.name or f"User #{st.user_id}",
            "rank": u.rank,
            "x": st.x,
            "y": st.y,
            "transport_code": st.transport_code,
            "speed": st.speed,
            "avatar": st.avatar_json or {},
            "online": st.user_id in online_ids,
        })

    return {
        "org_id": user.org_id,
        "me": {
            "user_id": user.id,
            "plot_id": my_plot.id,
            "x": my_state.x,
            "y": my_state.y,
            "coins_balance": user.coins_balance,
        },
        "plots": plots_dto,
        "players": players_dto,
    }

@world_router.get("/api/v1/world/plots/{plot_id}/wall")
async def get_plot_wall(
    plot_id: int,
    user: User = Depends(get_current_user),
    storage: StorageProtocol = Depends(get_storage),
):
    posts = await storage.get_plot_wall_posts(plot_id, limit=30)
    all_users = {u.id: u for u in await storage.get_all_users()}
    return [
        {
            "id": post.id,
            "author_user_id": post.author_user_id,
            "author_name": (all_users.get(post.author_user_id).name if all_users.get(post.author_user_id) else "Волонтер"),
            "text": post.text,
            "created_at": post.created_at,
        }
        for post in posts
    ]

@world_router.post("/api/v1/world/plots/{plot_id}/wall")
async def create_plot_wall_post(
    plot_id: int,
    body: WallPostCreate,
    user: User = Depends(get_current_user),
    storage: StorageProtocol = Depends(get_storage),
):
    post = await storage.add_wall_post(plot_id=plot_id, author_user_id=user.id, text=body.text)
    dto = {
        "id": post.id,
        "plot_id": plot_id,
        "author_user_id": user.id,
        "author_name": user.name or f"User #{user.id}",
        "text": post.text,
        "created_at": post.created_at.isoformat() if post.created_at else None,
    }
    await world_manager.broadcast(user.org_id, {"type": "new_wall_post", "post": dto})
    return dto

@world_router.websocket("/ws/world")
async def world_websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...),
):
    auth: AuthService = websocket.app.state.auth
    storage: StorageProtocol = websocket.app.state.storage

    payload = auth.verify_access_token(token)
    if not payload:
        await websocket.close(code=4401)
        return

    user = await storage.get_user(pk=payload.user_id)
    if not user or user.deleted:
        await websocket.close(code=4403)
        return

    _, state = await storage.get_or_create_player_world_profile(user.id, user.org_id)
    cur_x, cur_y, speed = state.x, state.y, state.speed

    await world_manager.connect(user.org_id, user.id, websocket)
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "move":
                tx, ty, duration_ms = calc_move_duration_ms(cur_x, cur_y, data.get("x", cur_x), data.get("y", cur_y), speed)
                cur_x, cur_y = tx, ty
                await storage.update_player_position(user.id, tx, ty)
                await world_manager.broadcast(
                    user.org_id,
                    {
                        "type": "player_moved",
                        "user_id": user.id,
                        "x": tx,
                        "y": ty,
                        "duration_ms": duration_ms,
                    },
                )
    except WebSocketDisconnect:
        await world_manager.disconnect(user.org_id, user.id, websocket)

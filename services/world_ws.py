import logging
import math
from collections import defaultdict
from typing import Dict

from fastapi import WebSocket

logger = logging.getLogger("world_ws")

MAP_MAX_X = 2400
MAP_MAX_Y = 1800

class WorldConnectionManager:
    """Управление WebSocket-комнатами фондов (org_{id}) в реальном времени."""

    def __init__(self):
        # org_id -> {user_id: WebSocket}
        self.rooms: Dict[int, Dict[int, WebSocket]] = defaultdict(dict)

    def get_online_user_ids(self, org_id: int) -> set[int]:
        return set(self.rooms.get(org_id, {}).keys())

    async def connect(self, org_id: int, user_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        # Если открыта вторая вкладка тем же пользователем — закрываем старое соединение
        old_ws = self.rooms[org_id].get(user_id)
        if old_ws is not None:
            try:
                await old_ws.close(code=4001, reason="Connected from another tab")
            except Exception:
                pass
        self.rooms[org_id][user_id] = websocket
        await self.broadcast(org_id, {"type": "player_online", "user_id": user_id}, exclude_user_id=user_id)

    async def disconnect(self, org_id: int, user_id: int, websocket: WebSocket) -> None:
        room = self.rooms.get(org_id)
        if room and room.get(user_id) is websocket:
            room.pop(user_id, None)
            # Игрок переходит в статус "припаркован оффлайн" (не исчезает с карты!)
            await self.broadcast(org_id, {"type": "player_offline", "user_id": user_id})

    async def broadcast(self, org_id: int, message: dict, exclude_user_id: int | None = None) -> None:
        room = self.rooms.get(org_id)
        if not room:
            return
        dead_users = []
        for uid, ws in list(room.items()):
            if exclude_user_id is not None and uid == exclude_user_id:
                continue
            try:
                await ws.send_json(message)
            except Exception:
                dead_users.append(uid)
        for uid in dead_users:
            room.pop(uid, None)

def calc_move_duration_ms(x1: int, y1: int, x2: int, y2: int, speed: int) -> tuple[int, int, int]:
    """Ограничивает координаты картой и вычисляет длительность плавного движения."""
    target_x = max(40, min(MAP_MAX_X - 40, int(x2)))
    target_y = max(40, min(MAP_MAX_Y - 40, int(y2)))
    dist = math.hypot(target_x - x1, target_y - y1)
    eff_speed = max(60, int(speed))
    duration_ms = max(150, int((dist / eff_speed) * 1000))
    return target_x, target_y, duration_ms

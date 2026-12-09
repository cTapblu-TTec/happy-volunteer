import datetime
from typing import List, Optional, Tuple
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Plot, WallPost, PlayerState, User

def calc_plot_coords(plot_index: int) -> Tuple[int, int, int, int]:
    """
    Вычисляет координаты участка и его парковки по порядковому номеру слота.
    Возвращает (house_x, house_y, park_x, park_y).
    """
    cols = 4
    col = plot_index % cols
    row = plot_index // cols
    house_x = 260 + col * 340
    house_y = 220 + row * 280
    park_x = house_x
    park_y = house_y + 95  # Парковка прямо перед калиткой участка
    return house_x, house_y, park_x, park_y

async def get_or_create_player_world_profile(
    session: AsyncSession, user_id: int, org_id: int
) -> Tuple[Plot, PlayerState]:
    """
    Гарантирует, что у волонтера есть личный участок в квартале фонда и состояние игрока.
    """
    res_plot = await session.execute(
        select(Plot).where(and_(Plot.org_id == org_id, Plot.user_id == user_id))
    )
    plot = res_plot.scalar_one_or_none()

    if plot is None:
        max_idx_res = await session.execute(
            select(func.coalesce(func.max(Plot.plot_index), -1)).where(Plot.org_id == org_id)
        )
        next_idx = int(max_idx_res.scalar_one()) + 1
        user_res = await session.execute(select(User).where(User.id == user_id))
        user = user_res.scalar_one_or_none()
        title = f"Участок {user.name}" if (user and user.name) else f"Участок #{next_idx + 1}"

        plot = Plot(org_id=org_id, user_id=user_id, plot_index=next_idx, title=title, decor_json={})
        session.add(plot)
        await session.flush()

    res_state = await session.execute(
        select(PlayerState).where(PlayerState.user_id == user_id)
    )
    state = res_state.scalar_one_or_none()

    if state is None:
        _, _, park_x, park_y = calc_plot_coords(plot.plot_index)
        state = PlayerState(
            user_id=user_id,
            org_id=org_id,
            x=park_x,
            y=park_y,
            transport_code="scooter_basic",
            speed=180,
        )
        session.add(state)
        await session.flush()

    return plot, state

async def get_org_world_snapshot(session: AsyncSession, org_id: int) -> Tuple[List[Plot], List[PlayerState]]:
    """Возвращает все участки фонда и всех игроков (онлайн и оффлайн на парковках)."""
    plots_res = await session.execute(
        select(Plot).where(Plot.org_id == org_id).order_by(Plot.plot_index.asc())
    )
    states_res = await session.execute(
        select(PlayerState).where(PlayerState.org_id == org_id)
    )
    return list(plots_res.scalars().all()), list(states_res.scalars().all())

async def update_player_position(session: AsyncSession, user_id: int, x: int, y: int) -> None:
    res = await session.execute(select(PlayerState).where(PlayerState.user_id == user_id))
    state = res.scalar_one_or_none()
    if state:
        state.x = x
        state.y = y
        state.updated_at = datetime.datetime.now()
        await session.flush()

async def add_wall_post(session: AsyncSession, plot_id: int, author_user_id: int, text: str) -> WallPost:
    post = WallPost(plot_id=plot_id, author_user_id=author_user_id, text=text.strip()[:500])
    session.add(post)
    await session.flush()
    return post

async def get_plot_wall_posts(session: AsyncSession, plot_id: int, limit: int = 30) -> List[WallPost]:
    res = await session.execute(
        select(WallPost)
        .where(WallPost.plot_id == plot_id)
        .order_by(WallPost.created_at.desc(), WallPost.id.desc())
        .limit(limit)
    )
    return list(res.scalars().all())

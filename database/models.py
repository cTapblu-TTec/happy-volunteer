import datetime
from typing import List, Optional

from sqlalchemy import (
    BigInteger, String, Integer, Boolean, Table, Column, ForeignKey,
    CheckConstraint, Index, Text, UniqueConstraint, JSON, func
)
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(AsyncAttrs, DeclarativeBase):
    def __str__(self):
        val = (
            getattr(self, 'name', None)
            or getattr(self, 'tg_user_name', None)
            or getattr(self, 'tg_id', None)
            or getattr(self, 'vk_id', None)
            or getattr(self, 'id', None)
        )
        return str(val) if val is not None else "unknown"

    def __repr__(self):
        return f"<{self.__class__.__name__}({self.__str__()})>"



butt_in_group = Table(
    "butt_group",
    Base.metadata,
    Column("buttons_id", ForeignKey("buttons.id", ondelete="CASCADE"), primary_key=True),
    Column("groups_id", ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("coins_balance >= 0", name="ck_users_coins_balance_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, unique=True)
    # --- НОВЫЕ ПОЛЯ ---
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        default=1,
        server_default="1",
        index=True,
    )
    coins_balance: Mapped[int] = mapped_column(
        Integer(),
        default=0,
        server_default="0",
    )

    name: Mapped[Optional[str]] = mapped_column(String(128))
    created_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())
    deleted: Mapped[bool] = mapped_column(Boolean, server_default='False', index=True)
    role: Mapped[str] = mapped_column(String(), default='user')
    rank: Mapped[Optional[str]] = mapped_column(String(30))

    vk_id: Mapped[Optional[int]] = mapped_column(BigInteger(), unique=True, nullable=True, index=True)
    vk_first_name: Mapped[Optional[str]] = mapped_column(String(30))
    vk_last_name: Mapped[Optional[str]] = mapped_column(String(30))

    tg_id: Mapped[Optional[int]] = mapped_column(BigInteger(), unique=True, nullable=True, index=True)
    tg_user_name: Mapped[Optional[str]] = mapped_column(String(64))
    tg_first_name: Mapped[Optional[str]] = mapped_column(String(30))
    tg_last_name: Mapped[Optional[str]] = mapped_column(String(30))

    child_name: Mapped[Optional[str]] = mapped_column(String(30))
    menu: Mapped[Optional[str]] = mapped_column(String(30))
    last_button: Mapped[Optional[str]] = mapped_column(String(30))
    use_many_blocks: Mapped[bool] = mapped_column(Boolean, server_default='True')
    menu_mess_id: Mapped[Optional[int]] = mapped_column(BigInteger())

    user_medals: Mapped[List["UserMedal"]] = relationship(back_populates="user", lazy="selectin")
    organization: Mapped[Optional["Organization"]] = relationship(
        "Organization",
        back_populates="users",
        foreign_keys=[org_id],
    )

class Button(Base):
    __tablename__ = "buttons"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(30), index=True)

    motive_id: Mapped[int] = mapped_column(ForeignKey("motives.id"))
    motive: Mapped["Motive"] = relationship()

    group_buttons: Mapped[List["Group"]] = relationship(secondary=butt_in_group, passive_deletes=True)

    work_file_id: Mapped[Optional[int]] = mapped_column(ForeignKey("files.id"))
    work_file: Mapped[Optional["File"]] = relationship(foreign_keys=[work_file_id])

    num_block: Mapped[Optional[int]] = mapped_column(Integer())
    size_blok: Mapped[int] = mapped_column(Integer(), default=3)
    name_block: Mapped[Optional[str]] = mapped_column(String(30))

    shablon_file_id: Mapped[Optional[int]] = mapped_column(ForeignKey("files.id"))
    shablon_file: Mapped[Optional["File"]] = relationship(foreign_keys=[shablon_file_id])

    active: Mapped[bool] = mapped_column(Boolean, server_default='True', index=True)
    sort: Mapped[int] = mapped_column(Integer(), default=1)
    hidden: Mapped[bool] = mapped_column(Boolean, server_default='False')
    allowed_users: Mapped[Optional[str]] = mapped_column("users", String())
    specification: Mapped[str] = mapped_column(String(50), default='Описание кнопки')
    statistical: Mapped[bool] = mapped_column(Boolean, server_default='True')


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(30))
    en_name: Mapped[Optional[str]] = mapped_column(String())
    allowed_users: Mapped[Optional[str]] = mapped_column("users", String())
    hidden: Mapped[bool] = mapped_column(Boolean, server_default='False')
    specification: Mapped[str] = mapped_column(String(50), default='Описание группы кнопок')


class File(Base):
    __tablename__ = "files"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    num_line: Mapped[int] = mapped_column(Integer(), default=0)
    length: Mapped[Optional[int]] = mapped_column(Integer())
    id_in_tg_id: Mapped[Optional[int]] = mapped_column(Integer())
    vk_id_for_files: Mapped[Optional[int]] = mapped_column(String())

class TgFileId(Base):
    __tablename__ = "tg_id_for_files"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tg_file_id: Mapped[str] = mapped_column(String())
    name: Mapped[str] = mapped_column(String(30))
    next_file_id: Mapped[Optional[str]] = mapped_column(String())
    created_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())


class Guest(Base):
    __tablename__ = "guests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, unique=True)
    created_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())
    name: Mapped[Optional[str]] = mapped_column(String(30))

    vk_id: Mapped[Optional[int]] = mapped_column(BigInteger(), unique=True, nullable=True, index=True)
    vk_first_name: Mapped[Optional[str]] = mapped_column(String(30))
    vk_last_name: Mapped[Optional[str]] = mapped_column(String(30))

    tg_id: Mapped[Optional[int]] = mapped_column(BigInteger(), unique=True, nullable=True, index=True)
    tg_user_name: Mapped[Optional[str]] = mapped_column(String(30))
    tg_first_name: Mapped[Optional[str]] = mapped_column(String(30))
    tg_last_name: Mapped[Optional[str]] = mapped_column(String(30))


class Motive(Base):
    __tablename__ = "motives"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(60), default='Спасти ребенка', unique=True)


class DayStatistic(Base):
    __tablename__ = "day_statistic"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    clicks: Mapped[int] = mapped_column(Integer(), default=0)
    motive: Mapped[str] = mapped_column(String(60))
    user_id: Mapped[int] = mapped_column(BigInteger(), index=True)
    button_name: Mapped[str] = mapped_column(String(30))
    links: Mapped[int] = mapped_column(Integer(), default=0)
    template: Mapped[bool] = mapped_column(Boolean, default=False)
    statistical: Mapped[bool] = mapped_column(Boolean, default=True)


class TotalStatistic(Base):
    __tablename__ = "total_statistic"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    motive: Mapped[str] = mapped_column(String(60), index=True)

    total_clicks: Mapped[int] = mapped_column(Integer(), default=0)
    total_medals: Mapped[int] = mapped_column(Integer(), default=0)
    days_active: Mapped[int] = mapped_column(Integer(), default=1)

    last_update: Mapped[datetime.datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    # Связь для удобства (опционально)
    user: Mapped["User"] = relationship()


class AdmChat(Base):
    __tablename__ = "adm_chats"

    chat_id: Mapped[int] = mapped_column(BigInteger(), primary_key=True)
    id_msg_lvl1: Mapped[Optional[int]] = mapped_column(Integer())
    id_msg_lvl2: Mapped[Optional[int]] = mapped_column(Integer())
    id_msg_lvl3: Mapped[Optional[int]] = mapped_column(Integer())
    id_msg_lvl4: Mapped[Optional[int]] = mapped_column(Integer())
    id_msg_system: Mapped[Optional[int]] = mapped_column(Integer())
    menu_back: Mapped[bool] = mapped_column(Boolean, default=False)
    menu_cancel: Mapped[bool] = mapped_column(Boolean, default=False)
    '''
    setting: Mapped[Optional[str]] = mapped_column(String(30))
    option: Mapped[Optional[str]] = mapped_column(String(30))
    tool: Mapped[Optional[str]] = mapped_column(String(30))
    value: Mapped[Optional[str]] = mapped_column(String(30))
    state: Mapped[Optional[str]] = mapped_column(String(30))
    '''


class Moderator(Base):
    __tablename__ = "moderators"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    user: Mapped["User"] = relationship()

    access_to_buttons_tools: Mapped[bool] = mapped_column(Boolean, default=False)
    access_to_files_tools: Mapped[bool] = mapped_column(Boolean, default=False)
    access_to_groups_tools: Mapped[bool] = mapped_column(Boolean, default=False)
    access_to_users_tools: Mapped[bool] = mapped_column(Boolean, default=False)
    access_to_state_tools: Mapped[bool] = mapped_column(Boolean, default=False)


class Medal(Base):
    __tablename__ = "medals"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(20), default="achievement")  # daily | weekly | achievement
    threshold: Mapped[Optional[int]] = mapped_column(Integer(), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, server_default='True')


class UserMedal(Base):
    __tablename__ = "user_medals"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    medal_id: Mapped[int] = mapped_column(ForeignKey("medals.id", ondelete="CASCADE"), index=True)
    awarded_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now(), index=True)
    comment: Mapped[Optional[str]] = mapped_column(String(120))

    user: Mapped["User"] = relationship(back_populates="user_medals")
    medal: Mapped["Medal"] = relationship()

class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)

    vk_group_id: Mapped[Optional[int]] = mapped_column(BigInteger(), unique=True, nullable=True, index=True)
    vk_confirmation_token: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    vk_secret_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    treasurer_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL", use_alter=True, name="fk_org_treasurer"),
        nullable=True,
    )
    treasurer: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[treasurer_user_id],
    )


    coins_per_like: Mapped[int] = mapped_column(Integer(), default=5, server_default="5")
    coins_per_repost: Mapped[int] = mapped_column(Integer(), default=15, server_default="15")
    coins_per_comment: Mapped[int] = mapped_column(Integer(), default=10, server_default="10")
    coins_per_100_rub: Mapped[int] = mapped_column(Integer(), default=100, server_default="100")

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="True")
    created_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())

    users: Mapped[List["User"]] = relationship(
        "User",
        back_populates="organization",
        foreign_keys="User.org_id",
    )


class CoinTransaction(Base):
    __tablename__ = "coin_transactions"
    __table_args__ = (
        Index("ix_coin_tx_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger(), primary_key=True, autoincrement=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    amount: Mapped[int] = mapped_column(Integer())
    balance_after: Mapped[int] = mapped_column(Integer())

    reason: Mapped[str] = mapped_column(String(32))
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)

    created_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())


class SocialAction(Base):
    __tablename__ = "social_actions"
    __table_args__ = (
        UniqueConstraint(
            "org_id", "user_id", "vk_group_id", "vk_post_id", "action_type",
            name="uq_social_action_unique_event",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger(), primary_key=True, autoincrement=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    vk_group_id: Mapped[int] = mapped_column(BigInteger())
    vk_post_id: Mapped[int] = mapped_column(BigInteger())
    action_type: Mapped[str] = mapped_column(String(16))  # like | repost | comment
    coins_awarded: Mapped[int] = mapped_column(Integer())

    created_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())


class Donation(Base):
    __tablename__ = "donations"
    __table_args__ = (
        CheckConstraint("amount_rub > 0", name="ck_donations_amount_rub_positive"),
        CheckConstraint("coins_amount >= 0", name="ck_donations_coins_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])

    amount_rub: Mapped[int] = mapped_column(Integer())
    coins_amount: Mapped[int] = mapped_column(Integer())

    source_platform: Mapped[str] = mapped_column(String(10))  # tg | vk
    receipt_ref: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending", index=True)
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reject_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())
    reviewed_at: Mapped[Optional[datetime.datetime]] = mapped_column(nullable=True)


class Plot(Base):
    """Личный участок волонтера в 2D-квартале фонда."""
    __tablename__ = "plots"
    __table_args__ = (
        UniqueConstraint("org_id", "plot_index", name="uq_plots_org_slot"),
        UniqueConstraint("org_id", "user_id", name="uq_plots_org_owner"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    # Порядковый номер участка на карте квартала (0, 1, 2...)
    plot_index: Mapped[int] = mapped_column(Integer())
    title: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    # Установленный декор на участке: {"fence": "wood", "tree": "oak", ...}
    decor_json: Mapped[dict] = mapped_column(JSON(), default=dict, server_default="{}")
    created_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())

    owner: Mapped["User"] = relationship("User", foreign_keys=[user_id])
    wall_posts: Mapped[List["WallPost"]] = relationship(
        "WallPost", back_populates="plot", cascade="all, delete-orphan"
    )


class WallPost(Base):
    """Записи на «стене» участка в стиле старого ВК."""
    __tablename__ = "wall_posts"
    __table_args__ = (
        Index("ix_wall_posts_plot_created", "plot_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger(), primary_key=True, autoincrement=True)
    plot_id: Mapped[int] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), index=True)
    author_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    text: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())

    plot: Mapped["Plot"] = relationship("Plot", back_populates="wall_posts")
    author: Mapped["User"] = relationship("User", foreign_keys=[author_user_id])


class PlayerState(Base):
    """Текущие координаты, транспорт и внешний вид («бумажная кукла») игрока."""
    __tablename__ = "player_states"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)

    # Последние зафиксированные координаты на карте (сохраняются и в оффлайне)
    x: Mapped[int] = mapped_column(Integer(), default=600, server_default="600")
    y: Mapped[int] = mapped_column(Integer(), default=450, server_default="450")

    # Текущий транспорт и его скорость (пикселей в секунду)
    transport_code: Mapped[str] = mapped_column(String(40), default="scooter_basic", server_default="scooter_basic")
    speed: Mapped[int] = mapped_column(Integer(), default=180, server_default="180")

    # Слои аватара ("бумажная кукла"): тело, одежда, прическа, цвет
    avatar_json: Mapped[dict] = mapped_column(
        JSON(),
        default=lambda: {"body": "default", "outfit": "hoodie_blue", "hair": "short_brown", "tint": "#ffffff"},
        server_default='{"body": "default", "outfit": "hoodie_blue", "hair": "short_brown", "tint": "#ffffff"}',
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])

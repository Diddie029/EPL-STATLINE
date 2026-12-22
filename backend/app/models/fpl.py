from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class FPLPlayer(Base):
    __tablename__ = "fpl_players"

    id: Mapped[int] = mapped_column(primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), unique=True, index=True)
    external_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    now_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    total_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    event_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    points_per_game: Mapped[float | None] = mapped_column(Numeric(6, 2))
    selected_by_percent: Mapped[float | None] = mapped_column(Numeric(6, 3))
    form: Mapped[float | None] = mapped_column(Numeric(6, 2))
    transfers_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    transfers_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    goals_scored: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assists: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clean_sheets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    goals_conceded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    own_goals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    penalties_saved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    penalties_missed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    yellow_cards: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    red_cards: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    saves: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bonus: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    influence: Mapped[float | None] = mapped_column(Numeric(8, 2))
    creativity: Mapped[float | None] = mapped_column(Numeric(8, 2))
    threat: Mapped[float | None] = mapped_column(Numeric(8, 2))
    ict_index: Mapped[float | None] = mapped_column(Numeric(8, 2))
    expected_goals: Mapped[float | None] = mapped_column(Numeric(8, 3))
    expected_assists: Mapped[float | None] = mapped_column(Numeric(8, 3))
    expected_goal_involvements: Mapped[float | None] = mapped_column(Numeric(8, 3))
    expected_goals_conceded: Mapped[float | None] = mapped_column(Numeric(8, 3))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    player: Mapped["Player"] = relationship()
    gameweeks: Mapped[list["FPLPlayerGameweek"]] = relationship(back_populates="fpl_player")

    __table_args__ = (
        CheckConstraint("now_cost >= 0", name="ck_fpl_player_cost"),
        Index("ix_fpl_players_points_cost", "total_points", "now_cost"),
    )


class FPLPlayerGameweek(Base):
    __tablename__ = "fpl_player_gameweeks"

    id: Mapped[int] = mapped_column(primary_key=True)
    fpl_player_id: Mapped[int] = mapped_column(
        ForeignKey("fpl_players.id", ondelete="CASCADE"), index=True
    )
    gameweek_id: Mapped[int] = mapped_column(ForeignKey("gameweeks.id", ondelete="CASCADE"), index=True)
    minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    goals_scored: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assists: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clean_sheets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    goals_conceded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    saves: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bonus: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    transfers_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    transfers_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    value: Mapped[int] = mapped_column(Integer, nullable=False)
    selected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    fpl_player: Mapped["FPLPlayer"] = relationship(back_populates="gameweeks")
    gameweek: Mapped["Gameweek"] = relationship()

    __table_args__ = (
        UniqueConstraint("fpl_player_id", "gameweek_id", name="uq_fpl_player_gameweek"),
        CheckConstraint("minutes BETWEEN 0 AND 150", name="ck_fpl_gameweek_minutes"),
        CheckConstraint("value >= 0", name="ck_fpl_gameweek_value"),
    )


class FPLManager(Base):
    __tablename__ = "fpl_managers"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    fpl_manager_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    team_name: Mapped[str | None] = mapped_column(String(200))
    overall_rank: Mapped[int | None] = mapped_column(Integer)
    overall_points: Mapped[int | None] = mapped_column(Integer)
    bank: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    team_value: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_gameweek: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="fpl_manager")
    squads: Mapped[list["FPLSquad"]] = relationship(back_populates="manager")
    transfers: Mapped[list["FPLTransfer"]] = relationship(back_populates="manager")

    __table_args__ = (
        CheckConstraint("fpl_manager_id > 0", name="ck_fpl_manager_id_positive"),
        CheckConstraint("bank >= 0", name="ck_fpl_manager_bank"),
        CheckConstraint("team_value >= 0", name="ck_fpl_manager_team_value"),
    )


class FPLSquad(Base):
    __tablename__ = "fpl_squads"

    id: Mapped[int] = mapped_column(primary_key=True)
    manager_id: Mapped[int] = mapped_column(ForeignKey("fpl_managers.id", ondelete="CASCADE"), index=True)
    gameweek_id: Mapped[int] = mapped_column(ForeignKey("gameweeks.id", ondelete="CASCADE"), index=True)
    formation: Mapped[str] = mapped_column(String(20), nullable=False)
    captain_player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="RESTRICT"))
    vice_captain_player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="RESTRICT"))
    total_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    manager: Mapped["FPLManager"] = relationship(back_populates="squads")
    gameweek: Mapped["Gameweek"] = relationship()
    captain: Mapped["Player"] = relationship(foreign_keys=[captain_player_id])
    vice_captain: Mapped["Player"] = relationship(foreign_keys=[vice_captain_player_id])
    squad_players: Mapped[list["FPLSquadPlayer"]] = relationship(
        back_populates="squad", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("manager_id", "gameweek_id", name="uq_fpl_squad_manager_gameweek"),
        CheckConstraint("captain_player_id != vice_captain_player_id", name="ck_fpl_squad_captain_distinct"),
    )


class FPLSquadPlayer(Base):
    __tablename__ = "fpl_squad_players"

    id: Mapped[int] = mapped_column(primary_key=True)
    squad_id: Mapped[int] = mapped_column(ForeignKey("fpl_squads.id", ondelete="CASCADE"), index=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="RESTRICT"), index=True)
    is_starting: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_captain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_vice_captain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bench_position: Mapped[int | None] = mapped_column(Integer)

    squad: Mapped["FPLSquad"] = relationship(back_populates="squad_players")
    player: Mapped["Player"] = relationship()

    __table_args__ = (
        UniqueConstraint("squad_id", "player_id", name="uq_fpl_squad_player"),
        CheckConstraint("bench_position IS NULL OR bench_position BETWEEN 12 AND 15", name="ck_fpl_squad_bench_position"),
    )


class FPLTransfer(Base):
    __tablename__ = "fpl_transfers"

    id: Mapped[int] = mapped_column(primary_key=True)
    manager_id: Mapped[int] = mapped_column(ForeignKey("fpl_managers.id", ondelete="CASCADE"), index=True)
    gameweek_id: Mapped[int] = mapped_column(ForeignKey("gameweeks.id", ondelete="CASCADE"), index=True)
    player_in_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="RESTRICT"))
    player_out_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="RESTRICT"))
    transfer_cost: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    transfer_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    manager: Mapped["FPLManager"] = relationship(back_populates="transfers")
    gameweek: Mapped["Gameweek"] = relationship()
    player_in: Mapped["Player"] = relationship(foreign_keys=[player_in_id])
    player_out: Mapped["Player"] = relationship(foreign_keys=[player_out_id])

    __table_args__ = (
        CheckConstraint("player_in_id != player_out_id", name="ck_fpl_transfer_distinct_players"),
        CheckConstraint("transfer_cost >= 0", name="ck_fpl_transfer_cost"),
        Index("ix_fpl_transfers_manager_gameweek", "manager_id", "gameweek_id"),
    )

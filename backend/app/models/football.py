from datetime import date, datetime, timezone
from enum import Enum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PlayerPosition(str, Enum):
    GOALKEEPER = "GOALKEEPER"
    DEFENDER = "DEFENDER"
    MIDFIELDER = "MIDFIELDER"
    FORWARD = "FORWARD"


class FixtureStatus(str, Enum):
    SCHEDULED = "SCHEDULED"
    POSTPONED = "POSTPONED"
    LIVE = "LIVE"
    FINISHED = "FINISHED"
    CANCELLED = "CANCELLED"


class League(Base):
    __tablename__ = "leagues"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    abbreviation: Mapped[str] = mapped_column(String(20), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    seasons: Mapped[list["Season"]] = relationship(back_populates="league")

    __table_args__ = (
        Index("ix_leagues_name", "name"),
        Index("ix_leagues_country", "country"),
    )


class Season(Base):
    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(primary_key=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    league: Mapped["League"] = relationship(back_populates="seasons")
    gameweeks: Mapped[list["Gameweek"]] = relationship(back_populates="season")
    fixtures: Mapped[list["Fixture"]] = relationship(back_populates="season")
    player_histories: Mapped[list["PlayerClubHistory"]] = relationship(back_populates="season")

    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="ck_seasons_date_range"),
        UniqueConstraint("league_id", "name", name="uq_seasons_league_name"),
        Index("ix_seasons_league_current", "league_id", "is_current"),
        Index(
            "uq_seasons_one_current_per_league",
            "league_id",
            unique=True,
            postgresql_where=text("is_current = true"),
            sqlite_where=text("is_current = 1"),
        ),
    )


class Gameweek(Base):
    __tablename__ = "gameweeks"

    id: Mapped[int] = mapped_column(primary_key=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id", ondelete="CASCADE"), index=True)
    gameweek_number: Mapped[int] = mapped_column(Integer, nullable=False)
    deadline_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    season: Mapped["Season"] = relationship(back_populates="gameweeks")
    fixtures: Mapped[list["Fixture"]] = relationship(back_populates="gameweek")

    __table_args__ = (
        CheckConstraint("gameweek_number > 0", name="ck_gameweeks_positive_number"),
        UniqueConstraint("season_id", "gameweek_number", name="uq_gameweeks_season_number"),
        Index("ix_gameweeks_season_current", "season_id", "is_current"),
    )


class Club(Base):
    __tablename__ = "clubs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    short_name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    stadium: Mapped[str | None] = mapped_column(String(150))
    city: Mapped[str | None] = mapped_column(String(100))
    founded_year: Mapped[int | None] = mapped_column(Integer)
    external_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    players: Mapped[list["Player"]] = relationship(back_populates="current_club")
    player_histories: Mapped[list["PlayerClubHistory"]] = relationship(back_populates="club")
    home_fixtures: Mapped[list["Fixture"]] = relationship(foreign_keys="Fixture.home_club_id", back_populates="home_club")
    away_fixtures: Mapped[list["Fixture"]] = relationship(foreign_keys="Fixture.away_club_id", back_populates="away_club")

    __table_args__ = (
        CheckConstraint("founded_year IS NULL OR founded_year BETWEEN 1800 AND 2100", name="ck_clubs_founded_year"),
        Index("ix_clubs_name", "name"),
    )


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str | None] = mapped_column(String(100))
    second_name: Mapped[str] = mapped_column(String(100), nullable=False)
    full_name: Mapped[str] = mapped_column(String(201), nullable=False)
    web_name: Mapped[str] = mapped_column(String(100), nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    nationality: Mapped[str | None] = mapped_column(String(100))
    position: Mapped[PlayerPosition] = mapped_column(SqlEnum(PlayerPosition, name="player_position"), nullable=False)
    current_club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id", ondelete="SET NULL"), index=True)
    shirt_number: Mapped[int | None] = mapped_column(Integer)
    photo_url: Mapped[str | None] = mapped_column(String(500))
    external_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    current_club: Mapped["Club | None"] = relationship(back_populates="players")
    club_histories: Mapped[list["PlayerClubHistory"]] = relationship(back_populates="player")

    __table_args__ = (
        CheckConstraint("shirt_number IS NULL OR shirt_number BETWEEN 1 AND 99", name="ck_players_shirt_number"),
        Index("ix_players_position_active", "position", "is_active"),
        Index("ix_players_web_name", "web_name"),
    )


class PlayerClubHistory(Base):
    __tablename__ = "player_club_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), index=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id", ondelete="CASCADE"), index=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id", ondelete="CASCADE"), index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    player: Mapped["Player"] = relationship(back_populates="club_histories")
    club: Mapped["Club"] = relationship(back_populates="player_histories")
    season: Mapped["Season"] = relationship(back_populates="player_histories")

    __table_args__ = (
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="ck_player_history_date_range"),
        UniqueConstraint("player_id", "club_id", "season_id", "start_date", name="uq_player_club_season_start"),
        Index("ix_player_history_player_season", "player_id", "season_id"),
    )


class Fixture(Base):
    __tablename__ = "fixtures"

    id: Mapped[int] = mapped_column(primary_key=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id", ondelete="CASCADE"), index=True)
    gameweek_id: Mapped[int | None] = mapped_column(ForeignKey("gameweeks.id", ondelete="SET NULL"), index=True)
    home_club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id", ondelete="RESTRICT"), index=True)
    away_club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id", ondelete="RESTRICT"), index=True)
    kickoff_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[FixtureStatus] = mapped_column(SqlEnum(FixtureStatus, name="fixture_status"), default=FixtureStatus.SCHEDULED, nullable=False)
    home_score: Mapped[int | None] = mapped_column(Integer)
    away_score: Mapped[int | None] = mapped_column(Integer)
    finished: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    season: Mapped["Season"] = relationship(back_populates="fixtures")
    gameweek: Mapped["Gameweek | None"] = relationship(back_populates="fixtures")
    home_club: Mapped["Club"] = relationship(foreign_keys=[home_club_id], back_populates="home_fixtures")
    away_club: Mapped["Club"] = relationship(foreign_keys=[away_club_id], back_populates="away_fixtures")
    match_statistics: Mapped[list["MatchStatistics"]] = relationship(back_populates="fixture")
    player_statistics: Mapped[list["PlayerMatchStatistics"]] = relationship(back_populates="fixture")

    __table_args__ = (
        CheckConstraint("home_club_id != away_club_id", name="ck_fixtures_distinct_clubs"),
        CheckConstraint("home_score IS NULL OR home_score >= 0", name="ck_fixtures_home_score"),
        CheckConstraint("away_score IS NULL OR away_score >= 0", name="ck_fixtures_away_score"),
        Index("ix_fixtures_season_gameweek", "season_id", "gameweek_id"),
        Index("ix_fixtures_status_kickoff", "status", "kickoff_time"),
    )


class MatchStatistics(Base):
    __tablename__ = "match_statistics"

    id: Mapped[int] = mapped_column(primary_key=True)
    fixture_id: Mapped[int] = mapped_column(ForeignKey("fixtures.id", ondelete="CASCADE"), index=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id", ondelete="CASCADE"), index=True)
    possession: Mapped[float | None] = mapped_column(Numeric(5, 2))
    shots: Mapped[int | None] = mapped_column(Integer)
    shots_on_target: Mapped[int | None] = mapped_column(Integer)
    corners: Mapped[int | None] = mapped_column(Integer)
    fouls: Mapped[int | None] = mapped_column(Integer)
    yellow_cards: Mapped[int | None] = mapped_column(Integer)
    red_cards: Mapped[int | None] = mapped_column(Integer)
    offsides: Mapped[int | None] = mapped_column(Integer)
    passes: Mapped[int | None] = mapped_column(Integer)
    pass_accuracy: Mapped[float | None] = mapped_column(Numeric(5, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    fixture: Mapped["Fixture"] = relationship(back_populates="match_statistics")
    club: Mapped["Club"] = relationship()

    __table_args__ = (
        UniqueConstraint("fixture_id", "club_id", name="uq_match_statistics_fixture_club"),
        CheckConstraint("possession IS NULL OR possession BETWEEN 0 AND 100", name="ck_match_possession"),
        CheckConstraint("pass_accuracy IS NULL OR pass_accuracy BETWEEN 0 AND 100", name="ck_match_pass_accuracy"),
    )


class PlayerMatchStatistics(Base):
    __tablename__ = "player_match_statistics"

    id: Mapped[int] = mapped_column(primary_key=True)
    fixture_id: Mapped[int] = mapped_column(ForeignKey("fixtures.id", ondelete="CASCADE"), index=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), index=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id", ondelete="CASCADE"), index=True)
    minutes_played: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    goals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assists: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shots: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shots_on_target: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    key_passes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tackles: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    interceptions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clean_sheet: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    saves: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    yellow_cards: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    red_cards: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expected_goals: Mapped[float | None] = mapped_column(Numeric(6, 3))
    expected_assists: Mapped[float | None] = mapped_column(Numeric(6, 3))
    total_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    fixture: Mapped["Fixture"] = relationship(back_populates="player_statistics")
    player: Mapped["Player"] = relationship()
    club: Mapped["Club"] = relationship()

    __table_args__ = (
        UniqueConstraint("fixture_id", "player_id", name="uq_player_match_statistics_fixture_player"),
        CheckConstraint("minutes_played BETWEEN 0 AND 150", name="ck_player_match_minutes"),
        CheckConstraint("yellow_cards BETWEEN 0 AND 2", name="ck_player_match_yellow_cards"),
        CheckConstraint("red_cards BETWEEN 0 AND 1", name="ck_player_match_red_cards"),
    )

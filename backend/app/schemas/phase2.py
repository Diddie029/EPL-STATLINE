from datetime import date, datetime
from decimal import Decimal
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.models.football import FixtureStatus, PlayerPosition

T = TypeVar("T")


class ListResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class LeagueCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    country: str = Field(min_length=1, max_length=100)
    abbreviation: str = Field(min_length=1, max_length=20)
    external_id: str | None = Field(default=None, max_length=100)


class LeagueUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    abbreviation: str | None = Field(default=None, max_length=20)
    external_id: str | None = Field(default=None, max_length=100)


class LeagueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    country: str
    abbreviation: str
    external_id: str | None
    created_at: datetime


class SeasonCreate(BaseModel):
    league_id: int
    name: str = Field(min_length=1, max_length=50)
    start_date: date
    end_date: date
    is_current: bool = False


class SeasonUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=50)
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool | None = None


class SeasonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    league_id: int
    name: str
    start_date: date
    end_date: date
    is_current: bool
    created_at: datetime


class GameweekCreate(BaseModel):
    season_id: int
    gameweek_number: int = Field(gt=0)
    deadline_time: datetime | None = None
    finished: bool = False
    is_current: bool = False


class GameweekUpdate(BaseModel):
    gameweek_number: int | None = Field(default=None, gt=0)
    deadline_time: datetime | None = None
    finished: bool | None = None
    is_current: bool | None = None


class GameweekResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    season_id: int
    gameweek_number: int
    deadline_time: datetime | None
    finished: bool
    is_current: bool
    created_at: datetime


class ClubCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    short_name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=20)
    logo_url: str | None = None
    stadium: str | None = None
    city: str | None = None
    founded_year: int | None = Field(default=None, ge=1800, le=2100)
    external_id: str | None = None


class ClubUpdate(ClubCreate):
    name: str | None = None
    short_name: str | None = None
    code: str | None = None


class ClubResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    short_name: str
    code: str
    logo_url: str | None
    stadium: str | None
    city: str | None
    founded_year: int | None
    external_id: str | None
    created_at: datetime
    updated_at: datetime


class PlayerCreate(BaseModel):
    first_name: str | None = None
    second_name: str = Field(min_length=1, max_length=100)
    full_name: str = Field(min_length=1, max_length=201)
    web_name: str = Field(min_length=1, max_length=100)
    date_of_birth: date | None = None
    nationality: str | None = None
    position: PlayerPosition
    current_club_id: int | None = None
    shirt_number: int | None = Field(default=None, ge=1, le=99)
    photo_url: str | None = None
    external_id: str | None = None
    is_active: bool = True


class PlayerUpdate(BaseModel):
    first_name: str | None = None
    second_name: str | None = None
    full_name: str | None = None
    web_name: str | None = None
    date_of_birth: date | None = None
    nationality: str | None = None
    position: PlayerPosition | None = None
    current_club_id: int | None = None
    shirt_number: int | None = Field(default=None, ge=1, le=99)
    photo_url: str | None = None
    is_active: bool | None = None


class PlayerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    first_name: str | None
    second_name: str
    full_name: str
    web_name: str
    date_of_birth: date | None
    nationality: str | None
    position: PlayerPosition
    current_club_id: int | None
    shirt_number: int | None
    photo_url: str | None
    external_id: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PlayerClubHistoryCreate(BaseModel):
    player_id: int
    club_id: int
    season_id: int
    start_date: date
    end_date: date | None = None
    is_current: bool = False


class PlayerClubHistoryUpdate(BaseModel):
    end_date: date | None = None
    is_current: bool | None = None


class PlayerClubHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    player_id: int
    club_id: int
    season_id: int
    start_date: date
    end_date: date | None
    is_current: bool


class FixtureCreate(BaseModel):
    season_id: int
    gameweek_id: int | None = None
    home_club_id: int
    away_club_id: int
    kickoff_time: datetime
    status: FixtureStatus = FixtureStatus.SCHEDULED
    external_id: str | None = None


class FixtureUpdate(BaseModel):
    kickoff_time: datetime | None = None
    status: FixtureStatus | None = None
    home_score: int | None = Field(default=None, ge=0)
    away_score: int | None = Field(default=None, ge=0)
    finished: bool | None = None


class FixtureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    season_id: int
    gameweek_id: int | None
    home_club_id: int
    away_club_id: int
    kickoff_time: datetime
    status: FixtureStatus
    home_score: int | None
    away_score: int | None
    finished: bool
    external_id: str | None
    created_at: datetime
    updated_at: datetime


class MatchStatisticsCreate(BaseModel):
    fixture_id: int
    club_id: int
    possession: Decimal | None = Field(default=None, ge=0, le=100)
    shots: int | None = Field(default=None, ge=0)
    shots_on_target: int | None = Field(default=None, ge=0)
    corners: int | None = Field(default=None, ge=0)
    fouls: int | None = Field(default=None, ge=0)
    yellow_cards: int | None = Field(default=None, ge=0)
    red_cards: int | None = Field(default=None, ge=0)
    offsides: int | None = Field(default=None, ge=0)
    passes: int | None = Field(default=None, ge=0)
    pass_accuracy: Decimal | None = Field(default=None, ge=0, le=100)


class MatchStatisticsUpdate(MatchStatisticsCreate):
    fixture_id: int | None = None
    club_id: int | None = None


class MatchStatisticsResponse(MatchStatisticsCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class PlayerMatchStatisticsCreate(BaseModel):
    fixture_id: int
    player_id: int
    club_id: int
    minutes_played: int = Field(default=0, ge=0, le=150)
    goals: int = Field(default=0, ge=0)
    assists: int = Field(default=0, ge=0)
    shots: int = Field(default=0, ge=0)
    shots_on_target: int = Field(default=0, ge=0)
    key_passes: int = Field(default=0, ge=0)
    passes: int = Field(default=0, ge=0)
    tackles: int = Field(default=0, ge=0)
    interceptions: int = Field(default=0, ge=0)
    clean_sheet: bool = False
    saves: int = Field(default=0, ge=0)
    yellow_cards: int = Field(default=0, ge=0, le=2)
    red_cards: int = Field(default=0, ge=0, le=1)
    expected_goals: Decimal | None = Field(default=None, ge=0)
    expected_assists: Decimal | None = Field(default=None, ge=0)
    total_points: int = Field(default=0)


class PlayerMatchStatisticsUpdate(PlayerMatchStatisticsCreate):
    fixture_id: int | None = None
    player_id: int | None = None
    club_id: int | None = None


class PlayerMatchStatisticsResponse(PlayerMatchStatisticsCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class FPLPlayerCreate(BaseModel):
    player_id: int
    external_id: str | None = None
    now_cost: int = Field(ge=0)
    total_points: int = 0


class FPLPlayerUpdate(BaseModel):
    external_id: str | None = None
    now_cost: int | None = Field(default=None, ge=0)
    total_points: int | None = None
    event_points: int | None = None
    form: Decimal | None = None


class FPLPlayerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    player_id: int
    external_id: str | None
    now_cost: int
    total_points: int
    event_points: int
    updated_at: datetime


class FPLPlayerGameweekCreate(BaseModel):
    fpl_player_id: int
    gameweek_id: int
    minutes: int = Field(default=0, ge=0, le=150)
    goals_scored: int = Field(default=0, ge=0)
    assists: int = Field(default=0, ge=0)
    clean_sheets: int = Field(default=0, ge=0)
    goals_conceded: int = Field(default=0, ge=0)
    saves: int = Field(default=0, ge=0)
    bonus: int = Field(default=0, ge=0)
    total_points: int = 0
    transfers_in: int = Field(default=0, ge=0)
    transfers_out: int = Field(default=0, ge=0)
    value: int = Field(ge=0)
    selected: int = Field(default=0, ge=0)


class FPLPlayerGameweekUpdate(BaseModel):
    minutes: int | None = Field(default=None, ge=0, le=150)
    goals_scored: int | None = Field(default=None, ge=0)
    assists: int | None = Field(default=None, ge=0)
    total_points: int | None = None
    value: int | None = Field(default=None, ge=0)


class FPLPlayerGameweekResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    fpl_player_id: int
    gameweek_id: int
    minutes: int
    goals_scored: int
    assists: int
    total_points: int
    value: int
    selected: int
    updated_at: datetime


class FPLManagerCreate(BaseModel):
    fpl_manager_id: int = Field(gt=0)
    team_name: str | None = Field(default=None, max_length=200)


class FPLManagerUpdate(BaseModel):
    team_name: str | None = Field(default=None, max_length=200)
    overall_rank: int | None = Field(default=None, ge=1)
    overall_points: int | None = Field(default=None, ge=0)
    bank: int | None = Field(default=None, ge=0)
    team_value: int | None = Field(default=None, ge=0)
    current_gameweek: int | None = Field(default=None, gt=0)


class FPLManagerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    fpl_manager_id: int
    team_name: str | None
    overall_rank: int | None
    overall_points: int | None
    bank: int
    team_value: int
    current_gameweek: int | None
    created_at: datetime
    updated_at: datetime


class FPLSquadPlayerCreate(BaseModel):
    player_id: int
    is_starting: bool = False
    is_captain: bool = False
    is_vice_captain: bool = False
    bench_position: int | None = Field(default=None, ge=12, le=15)


class FPLSquadCreate(BaseModel):
    manager_id: int
    gameweek_id: int
    formation: str = Field(min_length=3, max_length=20)
    captain_player_id: int
    vice_captain_player_id: int
    total_points: int = 0
    squad_players: list[FPLSquadPlayerCreate] = Field(default_factory=list)


class FPLSquadUpdate(BaseModel):
    formation: str | None = None
    captain_player_id: int | None = None
    vice_captain_player_id: int | None = None
    total_points: int | None = None


class FPLSquadPlayerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    squad_id: int
    player_id: int
    is_starting: bool
    is_captain: bool
    is_vice_captain: bool
    bench_position: int | None


class FPLSquadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    manager_id: int
    gameweek_id: int
    formation: str
    captain_player_id: int
    vice_captain_player_id: int
    total_points: int
    created_at: datetime
    updated_at: datetime
    squad_players: list[FPLSquadPlayerResponse] = Field(default_factory=list)


class FPLTransferCreate(BaseModel):
    manager_id: int
    gameweek_id: int
    player_in_id: int
    player_out_id: int
    transfer_cost: int = Field(default=0, ge=0)
    transfer_date: datetime


class FPLTransferUpdate(BaseModel):
    transfer_cost: int | None = Field(default=None, ge=0)
    transfer_date: datetime | None = None


class FPLTransferResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    manager_id: int
    gameweek_id: int
    player_in_id: int
    player_out_id: int
    transfer_cost: int
    transfer_date: datetime
    created_at: datetime

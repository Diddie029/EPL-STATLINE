from pydantic import BaseModel, ConfigDict


class FPLTeamSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: int
    name: str
    short_name: str
    code: int | None = None


class FPLElementSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: int
    first_name: str | None = None
    second_name: str
    web_name: str
    team: int
    element_type: int
    now_cost: int = 0
    total_points: int = 0
    event_points: int = 0
    points_per_game: str | None = None
    selected_by_percent: str | None = None
    form: str | None = None
    goals_scored: int = 0
    assists: int = 0
    clean_sheets: int = 0
    goals_conceded: int = 0
    yellow_cards: int = 0
    red_cards: int = 0
    saves: int = 0
    bonus: int = 0

from __future__ import annotations

import logging
import re
import threading
from datetime import date, datetime, timezone
from typing import Callable

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.integrations.fpl.client import FPLClient
from app.integrations.football_data.client import FootballDataClient
from app.models.fpl import FPLPlayer, FPLPlayerGameweek
from app.models.football import (
    Club,
    Fixture,
    FixtureStatus,
    Gameweek,
    League,
    MatchStatistics,
    Player,
    PlayerClubHistory,
    PlayerMatchStatistics,
    PlayerPosition,
    Season,
)
from app.models.sync import ProviderMapping, SyncLog, SyncStatus
from app.services.audit import redact_sensitive_text

logger = logging.getLogger("epl_statline.sync")

FPL_CLUB_NAME_ALIASES = {
    "BHA": {"brighton and hove albion"},
    "LEE": {"leeds united"},
    "MCI": {"manchester city"},
    "MUN": {"manchester united"},
    "NEW": {"newcastle united"},
    "NFO": {"nottingham forest"},
    "TOT": {"tottenham hotspur"},
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except (TypeError, ValueError):
        return None


class SyncService:
    def __init__(self, db: Session, initiated_by_user_id: int | None = None):
        self.db = db
        self.initiated_by_user_id = initiated_by_user_id
        self._lock = threading.Lock()

    def _mapping(self, provider: str, entity_type: str, provider_id: str) -> int | None:
        row = self.db.scalar(
            select(ProviderMapping).where(
                ProviderMapping.provider == provider,
                ProviderMapping.entity_type == entity_type,
                ProviderMapping.provider_id == str(provider_id),
            )
        )
        return row.internal_id if row else None

    def _set_mapping(
        self,
        provider: str,
        entity_type: str,
        provider_id: str,
        internal_id: int,
    ) -> None:
        row = self.db.scalar(
            select(ProviderMapping).where(
                ProviderMapping.provider == provider,
                ProviderMapping.entity_type == entity_type,
                ProviderMapping.provider_id == str(provider_id),
            )
        )
        if row:
            row.internal_id = internal_id
        else:
            self.db.add(
                ProviderMapping(
                    provider=provider,
                    entity_type=entity_type,
                    provider_id=str(provider_id),
                    internal_id=internal_id,
                )
            )

    @staticmethod
    def _normalize_club_name(value: str | None) -> str:
        normalized = (value or "").casefold().replace("&", " and ")
        normalized = re.sub(r"\b(?:a\.?f\.?c\.?|f\.?c\.?)\b", " ", normalized)
        return " ".join(re.sub(r"[^a-z0-9]+", " ", normalized).split())

    def _merge_duplicate_club(self, duplicate: Club, survivor: Club) -> None:
        if duplicate.id == survivor.id:
            return

        survivor.logo_url = survivor.logo_url or duplicate.logo_url
        survivor.stadium = survivor.stadium or duplicate.stadium
        survivor.city = survivor.city or duplicate.city
        survivor.founded_year = survivor.founded_year or duplicate.founded_year

        self.db.execute(
            update(Player)
            .where(Player.current_club_id == duplicate.id)
            .values(current_club_id=survivor.id)
        )
        self.db.execute(
            update(Fixture)
            .where(Fixture.home_club_id == duplicate.id)
            .values(home_club_id=survivor.id)
        )
        self.db.execute(
            update(Fixture)
            .where(Fixture.away_club_id == duplicate.id)
            .values(away_club_id=survivor.id)
        )
        self.db.execute(
            update(PlayerMatchStatistics)
            .where(PlayerMatchStatistics.club_id == duplicate.id)
            .values(club_id=survivor.id)
        )

        for history in self.db.scalars(
            select(PlayerClubHistory).where(PlayerClubHistory.club_id == duplicate.id)
        ).all():
            existing = self.db.scalar(
                select(PlayerClubHistory).where(
                    PlayerClubHistory.player_id == history.player_id,
                    PlayerClubHistory.club_id == survivor.id,
                    PlayerClubHistory.season_id == history.season_id,
                    PlayerClubHistory.start_date == history.start_date,
                )
            )
            if existing is None:
                history.club_id = survivor.id
            else:
                existing.is_current = existing.is_current or history.is_current
                if history.end_date and (
                    existing.end_date is None or history.end_date > existing.end_date
                ):
                    existing.end_date = history.end_date
                self.db.delete(history)

        statistic_fields = (
            "possession",
            "shots",
            "shots_on_target",
            "corners",
            "fouls",
            "yellow_cards",
            "red_cards",
            "offsides",
            "passes",
            "pass_accuracy",
        )
        for statistics in self.db.scalars(
            select(MatchStatistics).where(MatchStatistics.club_id == duplicate.id)
        ).all():
            existing = self.db.scalar(
                select(MatchStatistics).where(
                    MatchStatistics.fixture_id == statistics.fixture_id,
                    MatchStatistics.club_id == survivor.id,
                )
            )
            if existing is None:
                statistics.club_id = survivor.id
            else:
                for field in statistic_fields:
                    if getattr(existing, field) is None:
                        setattr(existing, field, getattr(statistics, field))
                self.db.delete(statistics)

        mappings = self.db.scalars(
            select(ProviderMapping).where(
                ProviderMapping.entity_type == "club",
                ProviderMapping.internal_id == duplicate.id,
            )
        ).all()
        for mapping in mappings:
            mapping.internal_id = survivor.id
        if duplicate.external_id and ":" in duplicate.external_id:
            provider, provider_id = duplicate.external_id.split(":", 1)
            self._set_mapping(provider, "club", provider_id, survivor.id)

        self.db.execute(delete(Club).where(Club.id == duplicate.id))
        self.db.flush()

    def _reconcile_fpl_clubs(self, teams: list[dict]) -> int:
        merged_count = 0
        for team in teams:
            provider_id = team.get("id")
            if provider_id is None:
                continue
            team_code = str(team.get("short_name") or "")
            normalized_name = self._normalize_club_name(team.get("name"))
            expected_names = {normalized_name}
            expected_names.update(FPL_CLUB_NAME_ALIASES.get(team_code.upper(), set()))

            mapped_id = self._mapping("fpl", "club", str(provider_id))
            if mapped_id is None:
                mapped_id = self.db.scalar(
                    select(Club.id).where(Club.external_id == f"fpl:{provider_id}")
                )
            clubs = self.db.scalars(select(Club)).all()
            candidates = [
                club
                for club in clubs
                if club.id == mapped_id
                or club.code.casefold() == team_code.casefold()
                or any(
                    self._normalize_club_name(value) in expected_names
                    for value in (club.name, club.short_name)
                )
            ]
            if not candidates:
                continue

            survivor = next((club for club in candidates if club.id == mapped_id), None)
            if survivor is None:
                survivor = next(
                    (
                        club
                        for club in candidates
                        if club.code.casefold() == team_code.casefold()
                    ),
                    candidates[0],
                )
            for duplicate in candidates:
                if duplicate.id != survivor.id:
                    self._merge_duplicate_club(duplicate, survivor)
                    merged_count += 1

            self._set_mapping("fpl", "club", str(provider_id), survivor.id)
            if not survivor.logo_url:
                survivor.logo_url = (
                    "https://resources.premierleague.com/"
                    f"premierleague/badges/70/t{provider_id}.png"
                )
        self.db.flush()
        return merged_count

    def _run(
        self,
        provider: str,
        synchronization_type: str,
        operation: Callable[[], dict[str, int]],
    ) -> SyncLog:
        if not self._lock.acquire(blocking=False):
            log = SyncLog(
                provider=provider,
                synchronization_type=synchronization_type,
                status=SyncStatus.FAILED,
                error_details="Synchronization is already running",
                initiated_by_user_id=self.initiated_by_user_id,
            )
            self.db.add(log)
            self.db.commit()
            return log

        log = SyncLog(
            provider=provider,
            synchronization_type=synchronization_type,
            status=SyncStatus.RUNNING,
            initiated_by_user_id=self.initiated_by_user_id,
        )
        self.db.add(log)
        self.db.commit()
        try:
            result = operation()
            log.status = SyncStatus.SUCCESS
            log.records_fetched = result.get("fetched", 0)
            log.records_inserted = result.get("inserted", 0)
            log.records_updated = result.get("updated", 0)
            log.records_skipped = result.get("skipped", 0)
            log.completed_at = utc_now()
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            log.status = SyncStatus.FAILED
            log.error_details = redact_sensitive_text(str(exc))
            log.completed_at = utc_now()
            self.db.add(log)
            self.db.commit()
            logger.error(
                "Synchronization failed: %s/%s (%s)",
                provider,
                synchronization_type,
                type(exc).__name__,
            )
        finally:
            self._lock.release()
        return log

    def sync_football_league(self) -> SyncLog:
        return self._run("football-data", "gameweeks", self._sync_football_competition)

    def sync_clubs(self) -> SyncLog:
        provider = (
            "football-data"
            if settings.football_data_enabled and settings.football_data_api_key
            else "fpl"
        )
        return self._run(provider, "clubs", self._sync_clubs)

    def sync_players(self) -> SyncLog:
        return self._run("fpl", "players", self._sync_fpl_players)

    def sync_fixtures(self) -> SyncLog:
        provider = "fpl" if settings.fpl_enabled else "football-data"
        return self._run(provider, "fixtures", self._sync_fixtures)

    def sync_gameweeks(self) -> SyncLog:
        return self._run("fpl", "gameweeks", self._sync_fpl_gameweeks)

    def sync_fpl(self) -> SyncLog:
        return self._run("fpl", "fpl", self._sync_fpl_data)

    def sync_managers(self) -> SyncLog:
        return self._run("fpl", "managers", self._sync_managers)

    def sync_gameweek_points(self, gameweek_id: int) -> SyncLog:
        return self._run("fpl", f"gameweek-points:{gameweek_id}", lambda: self._sync_gameweek_points(gameweek_id))

    def sync_full(self) -> list[SyncLog]:
        logs = []
        if settings.football_data_enabled and settings.football_data_api_key:
            logs.append(self.sync_football_league())
        if settings.fpl_enabled or (
            settings.football_data_enabled and settings.football_data_api_key
        ):
            logs.append(self.sync_clubs())
        if settings.fpl_enabled:
            logs.extend(
                [
                    self.sync_gameweeks(),
                    self.sync_players(),
                    self.sync_fixtures(),
                    self.sync_fpl(),
                ]
            )
        return logs

    def _sync_football_competition(self) -> dict[str, int]:
        client = FootballDataClient()
        payload = client.competition()
        area = payload.get("area") or {}
        league = self.db.scalar(
            select(League).where(League.external_id == "football-data:PL")
        )
        inserted = updated = 0
        if league is None:
            league = League(
                name=payload.get("name") or "Premier League",
                country=area.get("name") or "England",
                abbreviation=payload.get("code") or "PL",
                external_id="football-data:PL",
            )
            self.db.add(league)
            inserted += 1
        else:
            if payload.get("name"):
                league.name = payload["name"]
            updated += 1
        self.db.flush()

        current_season = payload.get("currentSeason") or {}
        start_date = parse_date(current_season.get("startDate"))
        end_date = parse_date(current_season.get("endDate"))
        season_name = (
            f"{start_date.year}/{str(end_date.year)[-2:]}"
            if start_date and end_date
            else current_season.get("id")
        )
        if start_date and end_date and season_name:
            season = self.db.scalar(
                select(Season).where(
                    Season.league_id == league.id,
                    Season.name == str(season_name),
                )
            )
            if season is None:
                season = Season(
                    league_id=league.id,
                    name=str(season_name),
                    start_date=start_date,
                    end_date=end_date,
                    is_current=True,
                )
                self.db.add(season)
                inserted += 1
            else:
                season.start_date = start_date
                season.end_date = end_date
                season.is_current = True
                updated += 1
            for other in self.db.scalars(
                select(Season).where(Season.league_id == league.id, Season.id != season.id)
            ):
                other.is_current = False
        self.db.commit()
        return {"fetched": 1, "inserted": inserted, "updated": updated, "skipped": 0}

    def _sync_clubs(self) -> dict[str, int]:
        if settings.football_data_enabled and settings.football_data_api_key:
            payload = FootballDataClient().teams()
            records = payload.get("teams") or []
            provider = "football-data"
            fpl_teams = (
                FPLClient().bootstrap().get("teams") or []
                if settings.fpl_enabled
                else []
            )
        else:
            bootstrap = FPLClient().bootstrap()
            records = bootstrap.get("teams") or []
            provider = "fpl"
            fpl_teams = records

        merged_count = self._reconcile_fpl_clubs(fpl_teams)
        inserted = skipped = 0
        updated = merged_count
        for record in records:
            provider_id = record.get("id")
            if provider_id is None:
                skipped += 1
                continue
            if provider == "football-data":
                name = record.get("name")
                short_name = record.get("shortName") or record.get("tla") or name
                code = record.get("tla") or f"FD{provider_id}"
                crest = record.get("crest")
                external_id = f"football-data:{provider_id}"
                stadium = record.get("venue")
                city = record.get("address")
                founded_year = record.get("founded")
            else:
                name = record.get("name")
                short_name = record.get("short_name") or name
                code = record.get("short_name") or f"FPL{provider_id}"
                crest = (
                    "https://resources.premierleague.com/"
                    f"premierleague/badges/70/t{provider_id}.png"
                )
                external_id = f"fpl:{provider_id}"
                stadium = None
                city = None
                founded_year = None
            if not name:
                skipped += 1
                continue

            club_id = self._mapping(provider, "club", str(provider_id))
            club = self.db.get(Club, club_id) if club_id else None
            if club is None:
                club = self.db.scalar(select(Club).where(Club.external_id == external_id))
            if club is None:
                club = self.db.scalar(select(Club).where(Club.code == str(code)[:20]))
            if club is None:
                club = self.db.scalar(select(Club).where(Club.name.ilike(name)))
            if club is None:
                club = Club(
                    name=name,
                    short_name=short_name,
                    code=code[:20],
                    logo_url=crest,
                    stadium=stadium,
                    city=city,
                    founded_year=founded_year,
                    external_id=external_id,
                )
                self.db.add(club)
                self.db.flush()
                inserted += 1
            else:
                club.name = name or club.name
                club.short_name = short_name or club.short_name
                club.code = code[:20]
                club.logo_url = crest or club.logo_url
                if stadium:
                    club.stadium = stadium
                if city:
                    club.city = city
                updated += 1
            self._set_mapping(provider, "club", str(provider_id), club.id)
        self.db.commit()
        return {
            "fetched": len(records),
            "inserted": inserted,
            "updated": updated,
            "skipped": skipped,
        }

    def _sync_fpl_gameweeks(self) -> dict[str, int]:
        payload = FPLClient().bootstrap()
        events = payload.get("events") or []
        season = self._ensure_current_season()

        inserted = updated = skipped = 0
        for event in events:
            number = event.get("id")
            if not isinstance(number, int):
                skipped += 1
                continue
            gameweek = self.db.scalar(
                select(Gameweek).where(
                    Gameweek.season_id == season.id,
                    Gameweek.gameweek_number == number,
                )
            )
            if gameweek is None:
                gameweek = Gameweek(
                    season_id=season.id,
                    gameweek_number=number,
                )
                self.db.add(gameweek)
                inserted += 1
            else:
                updated += 1
            gameweek.deadline_time = parse_datetime(event.get("deadline_time"))
            gameweek.finished = bool(event.get("finished"))
            gameweek.is_current = bool(event.get("is_current"))
        self.db.commit()
        return {
            "fetched": len(events),
            "inserted": inserted,
            "updated": updated,
            "skipped": skipped,
        }

    def _sync_fpl_players(self) -> dict[str, int]:
        payload = FPLClient().bootstrap()
        elements = payload.get("elements") or []
        position_map = {
            1: PlayerPosition.GOALKEEPER,
            2: PlayerPosition.DEFENDER,
            3: PlayerPosition.MIDFIELDER,
            4: PlayerPosition.FORWARD,
        }
        inserted = updated = skipped = 0
        for element in elements:
            provider_id = element.get("id")
            team_id = element.get("team")
            if provider_id is None:
                skipped += 1
                continue
            photo = element.get("photo")
            photo_id = photo.rsplit("/", 1)[-1].split(".", 1)[0] if isinstance(photo, str) else ""
            photo_url = (
                f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{photo_id}.png"
                if photo_id.isdigit()
                else None
            )
            club_id = self._mapping("fpl", "club", str(team_id))
            player_id = self._mapping("fpl", "player", str(provider_id))
            player = self.db.get(Player, player_id) if player_id else None
            if player is None:
                player = self.db.scalar(
                    select(Player).where(Player.external_id == f"fpl:{provider_id}")
                )
            if player is None:
                player = Player(
                    first_name=element.get("first_name"),
                    second_name=element.get("second_name") or "",
                    full_name=f"{element.get('first_name') or ''} {element.get('second_name') or ''}".strip(),
                    web_name=element.get("web_name") or element.get("second_name") or str(provider_id),
                    nationality=None,
                    position=position_map.get(element.get("element_type"), PlayerPosition.FORWARD),
                    current_club_id=club_id,
                    photo_url=photo_url,
                    external_id=f"fpl:{provider_id}",
                    is_active=bool(element.get("status") != "u"),
                )
                self.db.add(player)
                self.db.flush()
                inserted += 1
            else:
                player.first_name = element.get("first_name") or player.first_name
                player.second_name = element.get("second_name") or player.second_name
                player.full_name = f"{element.get('first_name') or ''} {element.get('second_name') or ''}".strip()
                player.web_name = element.get("web_name") or player.web_name
                player.position = position_map.get(element.get("element_type"), player.position)
                if club_id is not None:
                    player.current_club_id = club_id
                player.photo_url = photo_url or player.photo_url
                player.is_active = bool(element.get("status") != "u")
                updated += 1
            self._set_mapping("fpl", "player", str(provider_id), player.id)

            fpl_player = self.db.scalar(
                select(FPLPlayer).where(FPLPlayer.player_id == player.id)
            )
            if fpl_player is None:
                fpl_player = FPLPlayer(
                    player_id=player.id,
                    external_id=str(provider_id),
                    now_cost=int(element.get("now_cost") or 0),
                )
                self.db.add(fpl_player)
                inserted += 1
            else:
                fpl_player.now_cost = int(element.get("now_cost") or fpl_player.now_cost)
                updated += 1
            fpl_player.total_points = int(element.get("total_points") or 0)
            fpl_player.event_points = int(element.get("event_points") or 0)
            fpl_player.goals_scored = int(element.get("goals_scored") or 0)
            fpl_player.assists = int(element.get("assists") or 0)
            fpl_player.clean_sheets = int(element.get("clean_sheets") or 0)
            fpl_player.goals_conceded = int(element.get("goals_conceded") or 0)
            fpl_player.yellow_cards = int(element.get("yellow_cards") or 0)
            fpl_player.red_cards = int(element.get("red_cards") or 0)
            fpl_player.saves = int(element.get("saves") or 0)
            fpl_player.bonus = int(element.get("bonus") or 0)
            for field in (
                "points_per_game",
                "selected_by_percent",
                "form",
                "influence",
                "creativity",
                "threat",
                "ict_index",
                "expected_goals",
                "expected_assists",
                "expected_goal_involvements",
                "expected_goals_conceded",
            ):
                value = element.get(field)
                try:
                    setattr(fpl_player, field, float(value) if value not in (None, "") else None)
                except (TypeError, ValueError) as exc:
                    raise ValueError(
                        f"FPL player {provider_id} has an invalid {field} value"
                    ) from exc
            fpl_player.transfers_in = int(element.get("transfers_in") or 0)
            fpl_player.transfers_out = int(element.get("transfers_out") or 0)
            fpl_player.own_goals = int(element.get("own_goals") or 0)
            fpl_player.penalties_saved = int(element.get("penalties_saved") or 0)
            fpl_player.penalties_missed = int(element.get("penalties_missed") or 0)
        self.db.commit()
        return {
            "fetched": len(elements),
            "inserted": inserted,
            "updated": updated,
            "skipped": skipped,
        }

    def _sync_fixtures(self) -> dict[str, int]:
        payload = FPLClient().fixtures()
        season = self._ensure_current_season()

        inserted = updated = skipped = 0
        for fixture_data in payload:
            fixture_id = fixture_data.get("id")
            team_h = fixture_data.get("team_h")
            team_a = fixture_data.get("team_a")
            if fixture_id is None or team_h is None or team_a is None:
                skipped += 1
                continue
            home_id = self._mapping("fpl", "club", str(team_h))
            away_id = self._mapping("fpl", "club", str(team_a))
            if home_id is None or away_id is None:
                skipped += 1
                continue
            event_id = fixture_data.get("event")
            gameweek_id = None
            if event_id:
                gameweek = self.db.scalar(
                    select(Gameweek).where(
                        Gameweek.season_id == season.id,
                        Gameweek.gameweek_number == event_id,
                    )
                )
                gameweek_id = gameweek.id if gameweek else None

            fixture = self.db.scalar(
                select(Fixture).where(Fixture.external_id == f"fpl:{fixture_id}")
            )
            kickoff = parse_datetime(fixture_data.get("kickoff_time"))
            if fixture is None:
                if kickoff is None:
                    skipped += 1
                    continue
                fixture = Fixture(
                    season_id=season.id,
                    gameweek_id=gameweek_id,
                    home_club_id=home_id,
                    away_club_id=away_id,
                    kickoff_time=kickoff,
                    external_id=f"fpl:{fixture_id}",
                )
                self.db.add(fixture)
                inserted += 1
            else:
                if kickoff:
                    fixture.kickoff_time = kickoff
                fixture.gameweek_id = gameweek_id
                fixture.home_club_id = home_id
                fixture.away_club_id = away_id
                updated += 1
            fixture.home_score = fixture_data.get("team_h_score")
            fixture.away_score = fixture_data.get("team_a_score")
            fixture.finished = bool(fixture_data.get("finished"))
            fixture.status = (
                FixtureStatus.FINISHED
                if fixture.finished
                else FixtureStatus.LIVE
                if fixture_data.get("started")
                else FixtureStatus.SCHEDULED
            )
        self.db.commit()
        return {
            "fetched": len(payload),
            "inserted": inserted,
            "updated": updated,
            "skipped": skipped,
        }

    def _ensure_current_season(self) -> Season:
        league = self.db.scalar(
            select(League).where(League.external_id == "football-data:PL")
        )
        if league is None:
            league = self.db.scalar(select(League).where(League.abbreviation == "PL"))
        if league is None:
            league = League(
                name="Premier League",
                country="England",
                abbreviation="PL",
                external_id="fpl:PL",
            )
            self.db.add(league)
            self.db.flush()

        season = self.db.scalar(
            select(Season).where(
                Season.league_id == league.id,
                Season.is_current.is_(True),
            )
        )
        if season is not None:
            return season

        today = utc_now().date()
        start_year = today.year if today.month >= 7 else today.year - 1
        end_year = start_year + 1
        season_name = f"{start_year}/{str(end_year)[-2:]}"
        season = self.db.scalar(
            select(Season).where(
                Season.league_id == league.id,
                Season.name == season_name,
            )
        )
        if season is None:
            season = Season(
                league_id=league.id,
                name=season_name,
                start_date=date(start_year, 7, 1),
                end_date=date(end_year, 6, 30),
                is_current=True,
            )
            self.db.add(season)
        else:
            season.is_current = True
        self.db.flush()
        return season

    def _sync_fpl_data(self) -> dict[str, int]:
        self.sync_gameweeks()
        self.sync_players()
        self.sync_fixtures()
        count = self.db.query(FPLPlayer).count()
        return {"fetched": count, "inserted": 0, "updated": count, "skipped": 0}

    def _sync_managers(self) -> dict[str, int]:
        from app.models.fpl import FPLManager

        managers = self.db.query(FPLManager).all()
        fetched = updated = skipped = 0
        client = FPLClient()
        for manager in managers:
            try:
                payload = client.manager(manager.fpl_manager_id)
            except Exception:
                skipped += 1
                continue
            fetched += 1
            manager.team_name = payload.get("name") or manager.team_name
            manager.overall_points = payload.get("summary_overall_points")
            manager.overall_rank = payload.get("summary_overall_rank")
            manager.current_gameweek = payload.get("current_event")
            manager.bank = int(payload.get("last_deadline_bank") or 0)
            manager.team_value = int(payload.get("last_deadline_value") or 0)
            updated += 1
        self.db.commit()
        return {
            "fetched": fetched,
            "inserted": 0,
            "updated": updated,
            "skipped": skipped,
        }

    def _sync_gameweek_points(self, gameweek_id: int) -> dict[str, int]:
        payload = FPLClient().gameweek_live(gameweek_id)
        season = self.db.scalar(select(Season).where(Season.is_current.is_(True)))
        if season is None:
            raise ValueError("A current season is required before syncing gameweek points")
        gameweek = self.db.scalar(
            select(Gameweek).where(
                Gameweek.season_id == season.id,
                Gameweek.gameweek_number == gameweek_id,
            )
        )
        if gameweek is None:
            raise ValueError(f"Gameweek {gameweek_id} has not been synchronized")

        elements = (payload.get("elements") or {})
        inserted = updated = skipped = 0
        fetched = len(elements)
        for element_id, element in elements.items():
            fpl_id = str(element_id)
            player_id = self._mapping("fpl", "player", fpl_id)
            if player_id is None:
                skipped += 1
                continue
            fpl_player = self.db.scalar(select(FPLPlayer).where(FPLPlayer.player_id == player_id))
            if fpl_player is None:
                skipped += 1
                continue
            stats = element.get("stats") or {}
            row = self.db.scalar(
                select(FPLPlayerGameweek).where(
                    FPLPlayerGameweek.fpl_player_id == fpl_player.id,
                    FPLPlayerGameweek.gameweek_id == gameweek.id,
                )
            )
            if row is None:
                row = FPLPlayerGameweek(
                    fpl_player_id=fpl_player.id,
                    gameweek_id=gameweek.id,
                    value=fpl_player.now_cost,
                )
                self.db.add(row)
                inserted += 1
            else:
                updated += 1
            row.minutes = int(stats.get("minutes") or 0)
            row.goals_scored = int(stats.get("goals_scored") or 0)
            row.assists = int(stats.get("assists") or 0)
            row.clean_sheets = int(stats.get("clean_sheets") or 0)
            row.goals_conceded = int(stats.get("goals_conceded") or 0)
            row.saves = int(stats.get("saves") or 0)
            row.bonus = int(stats.get("bonus") or 0)
            row.total_points = int(stats.get("total_points") or 0)
        self.db.commit()
        return {
            "fetched": fetched,
            "inserted": inserted,
            "updated": updated,
            "skipped": skipped,
        }

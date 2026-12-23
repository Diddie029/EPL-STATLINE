from datetime import date, datetime, timedelta, timezone

from app.core.security import create_access_token, hash_password
from app.models.football import Club, Fixture, FixtureStatus, League, Player, PlayerPosition, Season
from app.models.fpl import FPLPlayer
from app.models.audit import AuditLog
from app.models.sync import SyncLog, SyncStatus
from app.models.user import User, UserRole
from app.services.audit import add_audit_log
from app.services.sync_service import SyncService


def test_overview_public_and_empty(db, client):
    response = client.get("/api/v1/premier-league/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["club_count"] == 0
    assert body["player_count"] == 0
    assert body["standings_available"] is False
    assert body["upcoming_fixtures"] == []
    assert body["recent_results"] == []


def test_public_club_and_player_directory(db, client):
    club = Club(
        name="Test City",
        short_name="TC",
        code="TC",
        logo_url="https://example.test/test-city.svg",
        external_id="test:1",
    )
    db.add(club)
    db.flush()
    player = Player(
        first_name="Test",
        second_name="Player",
        full_name="Test Player",
        web_name="Test",
        nationality="England",
        position=PlayerPosition.FORWARD,
        current_club_id=club.id,
        photo_url="https://example.test/player.png",
        external_id="test:player:1",
    )
    db.add(player)
    db.flush()
    fpl = FPLPlayer(player_id=player.id, external_id="1", now_cost=75, total_points=42)
    db.add(fpl)
    db.commit()

    clubs = client.get("/api/v1/premier-league/clubs?search=Test")
    assert clubs.status_code == 200
    assert clubs.json()["total"] == 1

    club_detail = client.get(f"/api/v1/premier-league/clubs/{club.id}")
    assert club_detail.status_code == 200
    assert club_detail.json()["club"]["name"] == "Test City"
    assert club_detail.json()["club"]["logo_url"] == "https://example.test/test-city.svg"
    assert club_detail.json()["squad"][0]["photo_url"] == "https://example.test/player.png"

    players = client.get("/api/v1/premier-league/players?search=Test&position=FORWARD&sort=points")
    assert players.status_code == 200
    assert players.json()["total"] == 1
    assert players.json()["items"][0]["fpl_points"] == 42
    assert players.json()["items"][0]["now_cost"] == 75
    assert players.json()["items"][0]["photo_url"] == "https://example.test/player.png"
    assert players.json()["items"][0]["club"]["logo_url"] == "https://example.test/test-city.svg"

    player_detail = client.get(f"/api/v1/premier-league/players/{player.id}")
    assert player_detail.status_code == 200
    assert player_detail.json()["fpl"]["total_points"] == 42
    assert player_detail.json()["player"]["photo_url"] == "https://example.test/player.png"


def test_fixture_filters_and_results(db, client):
    club = Club(name="Fixture Club", short_name="FC", code="FCC")
    away = Club(name="Away Club", short_name="AC", code="ACC")
    db.add_all([club, away])
    db.flush()
    league = League(name="Test League", country="Test", abbreviation="TL")
    db.add(league)
    db.flush()
    season = Season(
        league_id=league.id,
        name="Test Season",
        start_date=date(2026, 8, 1),
        end_date=date(2027, 5, 31),
    )
    db.add(season)
    db.flush()
    fixture = Fixture(
        season_id=season.id,
        home_club_id=club.id,
        away_club_id=away.id,
        kickoff_time=datetime.now(timezone.utc) + timedelta(days=1),
        status=FixtureStatus.SCHEDULED,
        finished=False,
    )
    db.add(fixture)
    db.commit()

    upcoming = client.get(f"/api/v1/premier-league/fixtures?season_id={season.id}&club_id={club.id}")
    assert upcoming.status_code == 200
    assert upcoming.json()["total"] == 1

    fixture.finished = True
    fixture.status = FixtureStatus.FINISHED
    fixture.home_score = 2
    fixture.away_score = 1
    db.commit()
    results = client.get(f"/api/v1/premier-league/results?club_id={club.id}")
    assert results.status_code == 200
    assert results.json()["items"][0]["home_score"] == 2


def test_standings_are_calculated_from_completed_fixtures(db, client):
    league = League(name="Premier League", country="England", abbreviation="PL")
    db.add(league)
    db.flush()
    season = Season(
        league_id=league.id,
        name="2026/27",
        start_date=date(2026, 7, 1),
        end_date=date(2027, 6, 30),
        is_current=True,
    )
    arsenal = Club(name="Arsenal", short_name="ARS", code="ARS", logo_url="https://example.test/ars.png")
    chelsea = Club(name="Chelsea", short_name="CHE", code="CHE")
    db.add_all([season, arsenal, chelsea])
    db.flush()
    db.add(
        Fixture(
            season_id=season.id,
            home_club_id=arsenal.id,
            away_club_id=chelsea.id,
            kickoff_time=datetime.now(timezone.utc) - timedelta(days=1),
            status=FixtureStatus.FINISHED,
            home_score=2,
            away_score=1,
            finished=True,
        )
    )
    db.commit()

    response = client.get("/api/v1/premier-league/standings")

    assert response.status_code == 200
    table = response.json()
    assert table["available"] is True
    assert table["items"][0]["club"]["name"] == "Arsenal"
    assert table["items"][0]["club"]["logo_url"] == "https://example.test/ars.png"
    assert (table["items"][0]["played"], table["items"][0]["points"]) == (1, 3)
    assert (table["items"][1]["played"], table["items"][1]["points"]) == (1, 0)


def test_admin_dashboard_and_user_management(db, client):
    admin = User(
        username="dashboardadmin",
        email="dashboardadmin@example.com",
        hashed_password="unused",
        role=UserRole.ADMIN,
    )
    user = User(
        username="dashboarduser",
        email="dashboarduser@example.com",
        hashed_password="unused",
        role=UserRole.USER,
    )
    protected_admin = User(
        username="protectedadmin",
        email="protectedadmin@example.com",
        hashed_password="unused",
        role=UserRole.SUPER_ADMIN,
    )
    db.add_all([admin, user, protected_admin])
    db.commit()
    token = create_access_token(str(admin.id), admin.role.value)
    headers = {"Authorization": f"Bearer {token}", "X-Request-ID": "user-update-test"}

    overview = client.get("/api/v1/admin/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["total_users"] == 3
    assert "fixture_count" in overview.json()

    users = client.get("/api/v1/admin/users?search=dashboarduser", headers=headers)
    assert users.status_code == 200
    assert users.json()["total"] == 1
    assert "hashed_password" not in users.json()["items"][0]

    updated = client.patch(
        f"/api/v1/admin/users/{user.id}",
        headers=headers,
        json={"role": "ANALYST", "is_active": False, "reason": "Account review"},
    )
    assert updated.status_code == 200
    assert updated.json()["role"] == "ANALYST"
    assert updated.json()["is_active"] is False
    assert updated.headers["x-request-id"] != "user-update-test"

    audit = client.get("/api/v1/admin/audit-logs?action=admin.user.update", headers=headers)
    assert audit.status_code == 200
    assert audit.json()["total"] == 1
    audit_entry = audit.json()["items"][0]
    assert audit_entry["actor_user_id"] == admin.id
    assert audit_entry["request_id"] == updated.headers["x-request-id"]
    assert audit_entry["resource_id"] == str(user.id)
    assert audit_entry["old_values"] == {"role": "USER", "is_active": True}
    assert audit_entry["new_values"] == {"role": "ANALYST", "is_active": False}
    assert audit_entry["reason"] == "Account review"

    protected_update = client.patch(
        f"/api/v1/admin/users/{protected_admin.id}",
        headers=headers,
        json={"is_active": False},
    )
    assert protected_update.status_code == 403

    user_token = create_access_token(str(user.id), user.role.value)
    denied = client.get(
        "/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert denied.status_code == 403
    super_token = create_access_token(str(protected_admin.id), protected_admin.role.value)
    super_admin_audit = client.get(
        "/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {super_token}"},
    )
    assert super_admin_audit.status_code == 200


def test_admin_sync_run_is_audited(db, client, monkeypatch):
    admin = User(
        username="syncauditadmin",
        email="syncauditadmin@example.com",
        hashed_password="unused",
        role=UserRole.ADMIN,
    )
    db.add(admin)
    db.commit()
    token = create_access_token(str(admin.id), admin.role.value)

    def fake_sync_clubs(service):
        log = SyncLog(provider="test", synchronization_type="clubs", status=SyncStatus.SUCCESS)
        service.db.add(log)
        service.db.commit()
        service.db.refresh(log)
        return log

    monkeypatch.setattr(SyncService, "sync_clubs", fake_sync_clubs)
    response = client.post(
        "/api/v1/admin/sync/clubs",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    audit = client.get(
        "/api/v1/admin/audit-logs?action=admin.sync.clubs",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert audit.status_code == 200
    assert audit.json()["total"] == 1
    assert audit.json()["items"][0]["outcome"] == "SUCCESS"
    assert audit.json()["items"][0]["resource_id"] == str(response.json()["id"])
    assert audit.json()["items"][0]["actor_user_id"] == admin.id
    assert audit.json()["items"][0]["request_id"] == response.headers["x-request-id"]

    def fake_sync_full(service):
        logs = [
            SyncLog(provider="test", synchronization_type="clubs", status=SyncStatus.SUCCESS),
            SyncLog(
                provider="test",
                synchronization_type="players",
                status=SyncStatus.PARTIAL_SUCCESS,
            ),
        ]
        service.db.add_all(logs)
        service.db.commit()
        for log in logs:
            service.db.refresh(log)
        return logs

    monkeypatch.setattr(SyncService, "sync_full", fake_sync_full)
    full_response = client.post(
        "/api/v1/admin/sync/full",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert full_response.status_code == 200
    full_audit = client.get(
        "/api/v1/admin/audit-logs?action=admin.sync.full",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert full_audit.status_code == 200
    full_entry = full_audit.json()["items"][0]
    assert full_entry["outcome"] == "PARTIAL_SUCCESS"
    assert full_entry["actor_user_id"] == admin.id
    assert full_entry["request_id"] == full_response.headers["x-request-id"]


def test_failed_sync_run_is_audited(db, client, monkeypatch):
    admin = User(
        username="failedsyncadmin",
        email="failedsyncadmin@example.com",
        hashed_password="unused",
        role=UserRole.ADMIN,
    )
    db.add(admin)
    db.commit()
    token = create_access_token(str(admin.id), admin.role.value)

    def fail_sync(self):
        raise RuntimeError("Provider unavailable")

    monkeypatch.setattr(SyncService, "_sync_clubs", fail_sync)
    response = client.post(
        "/api/v1/admin/sync/clubs",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "FAILED"
    audit = client.get(
        "/api/v1/admin/audit-logs?action=admin.sync.clubs&outcome=failed",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert audit.status_code == 200
    assert audit.json()["total"] == 1
    entry = audit.json()["items"][0]
    assert entry["actor_user_id"] == admin.id
    assert entry["request_id"] == response.headers["x-request-id"]
    assert entry["outcome"] == "FAILED"
    assert "Provider unavailable" not in str(entry)


def test_audit_log_redacts_nested_credentials(db):
    admin = User(
        username="auditredactadmin",
        email="auditredactadmin@example.com",
        hashed_password="unused",
        role=UserRole.ADMIN,
    )
    db.add(admin)
    db.commit()

    log = add_audit_log(
        db,
        actor=admin,
        action="admin.config.update",
        resource_type="configuration",
        resource_id="provider",
        request_id="redaction-test",
        new_values={
            "api_key": "key-value",
            "settings": {
                "password": "plain-password",
                "client_secret": "client-secret",
                "jwt": "jwt-value",
                "authorization": "Bearer token-value",
                "private_key": "private-key-value",
                "notes": "access_token=inline-token; raw eyJhbGci.eyJzdWI.signature",
            },
        },
        reason="Changed after Bearer reason-token",
    )
    db.commit()
    db.refresh(log)

    stored = db.get(AuditLog, log.id)
    assert stored.new_values == {
        "api_key": "[REDACTED]",
        "settings": {
            "password": "[REDACTED]",
            "client_secret": "[REDACTED]",
            "jwt": "[REDACTED]",
            "authorization": "[REDACTED]",
            "private_key": "[REDACTED]",
            "notes": "access_token=[REDACTED]; raw [REDACTED]",
        },
    }
    assert stored.reason == "Changed after Bearer [REDACTED]"


def test_standings_empty_and_not_found(db, client):
    standings = client.get("/api/v1/premier-league/standings")
    assert standings.status_code == 200
    assert standings.json()["available"] is False
    assert standings.json()["items"] == []

    missing_club = client.get("/api/v1/premier-league/clubs/999999")
    assert missing_club.status_code == 404
    missing_player = client.get("/api/v1/premier-league/players/999999")
    assert missing_player.status_code == 404

    invalid_players = client.get("/api/v1/premier-league/players?page_size=0")
    assert invalid_players.status_code == 422

from app.core.security import create_access_token, hash_password
from app.models.admin_center import FeatureFlag, Notification
from app.models.audit import AuditLog
from app.models.football import Player, PlayerPosition
from app.models.user import User, UserRole


def _user(db, role: UserRole, username: str) -> tuple[User, dict[str, str]]:
    user = User(
        username=username,
        email=f"{username}@example.com",
        hashed_password=hash_password("securepass1"),
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(str(user.id), user.role.value)
    return user, {"Authorization": f"Bearer {token}"}


def test_admin_data_updates_are_audited_and_credentials_redacted(client, db):
    admin, headers = _user(db, UserRole.SUPER_ADMIN, "dataadmin")
    player = Player(
        second_name="Example",
        full_name="Test Example",
        web_name="Example",
        position=PlayerPosition.FORWARD,
    )
    db.add(player)
    db.commit()
    db.refresh(player)

    response = client.patch(
        f"/api/v1/admin/data/players/{player.id}",
        headers=headers,
        json={
            "values": {"web_name": "Updated"},
            "reason": "Verified request Bearer abc123",
        },
    )

    assert response.status_code == 200
    assert response.json()["web_name"] == "Updated"
    audit = db.query(AuditLog).filter_by(action="admin.data.update").one()
    assert audit.actor_user_id == admin.id
    assert audit.request_id == response.headers["X-Request-ID"]
    assert audit.new_values == {"web_name": "Updated"}
    assert audit.reason == "Verified request Bearer [REDACTED]"


def test_admin_data_is_forbidden_to_user_and_disallows_read_only_writes(client, db):
    _, user_headers = _user(db, UserRole.USER, "regulardata")
    denied = client.get("/api/v1/admin/data/resources", headers=user_headers)
    assert denied.status_code == 403

    _, admin_headers = _user(db, UserRole.ADMIN, "limitedadmin")
    denied_write = client.patch(
        "/api/v1/admin/data/provider-mappings/1",
        headers=admin_headers,
        json={"values": {"provider_id": "replacement"}},
    )
    assert denied_write.status_code == 403


def test_fpl_optimizer_feature_flag_is_enforced(client, db):
    _, headers = _user(db, UserRole.USER, "optimizeruser")
    db.add(FeatureFlag(key="fpl_optimizer", enabled=False, description="Disabled for test"))
    db.commit()

    response = client.get("/api/v1/fpl/optimizer", headers=headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "The FPL optimizer is currently disabled"


def test_admin_health_and_data_quality_report_real_database_state(client, db):
    _, headers = _user(db, UserRole.SUPER_ADMIN, "healthadmin")

    health = client.get("/api/v1/admin/system/health", headers=headers)
    quality = client.get("/api/v1/admin/data/quality", headers=headers)

    assert health.status_code == 200
    assert health.json()["database"]["status"] == "unavailable"
    assert health.json()["operations_data_status"] == "available"
    assert quality.status_code == 200
    assert quality.json()["missing_active_player_club_mapping"] == 0
    assert quality.json()["failed_sync_imports"] == 0


def test_manual_incident_is_audited_and_notifies_admin_accounts(client, db):
    admin, headers = _user(db, UserRole.SUPER_ADMIN, "incidentadmin")

    response = client.post(
        "/api/v1/admin/incidents",
        headers=headers,
        json={
            "title": "Provider outage",
            "description": "Manual incident for a provider outage.",
            "severity": "ERROR",
            "source": "admin",
        },
    )

    assert response.status_code == 201
    audit = db.query(AuditLog).filter_by(action="admin.incident.create").one()
    assert audit.actor_user_id == admin.id
    assert db.query(Notification).filter_by(recipient_user_id=admin.id).count() == 1


def test_maintenance_setting_takes_effect_without_blocking_admin(client, db):
    _, headers = _user(db, UserRole.SUPER_ADMIN, "maintenanceadmin")

    updated = client.patch(
        "/api/v1/admin/settings",
        headers=headers,
        json={"maintenance_mode": True},
    )

    assert updated.status_code == 200
    assert client.get("/api/v1/leagues").status_code == 503
    assert client.get("/api/v1/admin/overview", headers=headers).status_code == 200


def test_notifications_are_private_to_the_recipient(client, db):
    admin, admin_headers = _user(db, UserRole.ADMIN, "notificationadmin")
    user, user_headers = _user(db, UserRole.USER, "notificationuser")
    notification = Notification(
        recipient_user_id=admin.id,
        title="Admin-only alert",
        body="Private administrative notification",
        severity="WARNING",
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)

    denied = client.patch(f"/api/v1/notifications/{notification.id}/read", headers=user_headers, json={})
    visible = client.get("/api/v1/notifications", headers=admin_headers)

    assert denied.status_code == 404
    assert visible.status_code == 200
    assert [item["id"] for item in visible.json()["items"]] == [notification.id]
    assert user.id != admin.id


def test_admin_notification_broadcast_redacts_credentials_and_is_audited(client, db):
    admin, headers = _user(db, UserRole.ADMIN, "broadcastadmin")

    response = client.post(
        "/api/v1/admin/notifications",
        headers=headers,
        json={
            "title": "Maintenance notice",
            "body": "Reference access_token=should-not-be-stored",
            "severity": "INFO",
            "link": "/admin",
        },
    )

    assert response.status_code == 201
    assert response.json()["sent"] == 1
    notice = db.query(Notification).filter_by(recipient_user_id=admin.id).one()
    assert notice.body == "Reference access_token=[REDACTED]"
    audit = db.query(AuditLog).filter_by(action="admin.notification.send").one()
    assert audit.actor_user_id == admin.id
    assert audit.request_id == response.headers["X-Request-ID"]


def test_admin_operations_read_endpoints_smoke(client, db):
    _, headers = _user(db, UserRole.SUPER_ADMIN, "operationsadmin")
    paths = [
        "/api/v1/admin/settings",
        "/api/v1/admin/feature-flags",
        "/api/v1/admin/sync/scheduler",
        "/api/v1/admin/security/events",
        "/api/v1/admin/requests",
        "/api/v1/admin/analytics/summary",
        "/api/v1/admin/developer/database/tables",
        "/api/v1/admin/developer/openapi",
        "/api/v1/admin/backups",
        "/api/v1/admin/incidents",
        "/api/v1/notifications",
    ]

    responses = [client.get(path, headers=headers) for path in paths]

    assert [response.status_code for response in responses] == [200] * len(paths)
    backup_status = responses[8].json()["capability"]
    assert backup_status["available"] is False
    assert backup_status["creation_implemented"] is False

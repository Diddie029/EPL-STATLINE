from app.core.security import create_access_token, hash_password
from app.models.user import User, UserRole


def test_app_starts(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_endpoints(client):
    assert client.get("/health").status_code == 200
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert "database" in response.json()


def test_registration_duplicate_and_login(client):
    payload = {"username": "analyst1", "email": "analyst@example.com", "password": "securepass1"}
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    assert response.json()["user"]["email"] == payload["email"]
    assert "hashed_password" not in response.json()["user"]

    duplicate = client.post("/api/v1/auth/register", json=payload)
    assert duplicate.status_code == 409

    login = client.post("/api/v1/auth/login", json={"email": payload["email"], "password": payload["password"]})
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_registration_validation_identifies_invalid_username(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"username": "not a valid username", "email": "valid@example.com", "password": "securepass1"},
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "username"]


def test_invalid_credentials(client):
    response = client.post("/api/v1/auth/login", json={"email": "missing@example.com", "password": "wrongpass"})
    assert response.status_code == 401


def test_jwt_me_and_protected_route(client):
    registration = client.post(
        "/api/v1/auth/register",
        json={"username": "member1", "email": "member@example.com", "password": "securepass1"},
    )
    token = registration.json()["access_token"]

    unauthorized = client.get("/api/v1/auth/me")
    assert unauthorized.status_code == 403 or unauthorized.status_code == 401

    authorized = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert authorized.status_code == 200
    assert authorized.json()["email"] == "member@example.com"


def test_role_permission_dependency(client, db):
    super_admin = User(
        username="root",
        email="root@example.com",
        hashed_password=hash_password("securepass1"),
        role=UserRole.SUPER_ADMIN,
    )
    user = User(
        username="regular",
        email="regular@example.com",
        hashed_password=hash_password("securepass1"),
        role=UserRole.USER,
    )
    db.add_all([super_admin, user])
    db.commit()
    db.refresh(super_admin)
    db.refresh(user)

    super_admin_token = create_access_token(str(super_admin.id), super_admin.role.value)
    user_token = create_access_token(str(user.id), user.role.value)

    assert super_admin_token
    assert user_token

    super_admin_response = client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {super_admin_token}"},
    )
    assert super_admin_response.status_code == 200

    user_response = client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert user_response.status_code == 403

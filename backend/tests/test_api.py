import base64
import io
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import User, Resource
from app.security import verify_password

DATA = {"login": "student1", "password": "Study2026!"}


@pytest.fixture
def setup():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([
            Resource(id=1, title="Open", classification="public", content="available"),
            Resource(id=2, title="Restricted", classification="secret", content="hidden"),
            Resource(id=3, title="Internal", classification="internal", content="internal"),
            Resource(id=4, title="Registry", classification="confidential", content="registry"),
        ])
        db.commit()

    def override():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override
    with TestClient(app) as client:
        yield client, engine
    app.dependency_overrides.clear()
    engine.dispose()


def auth(client):
    client.post("/api/register", json=DATA)
    response = client.post("/api/login", json=DATA)
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_registration(setup):
    client, engine = setup
    response = client.post("/api/register", json=DATA)
    assert response.status_code == 201
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.login == DATA["login"]))
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != DATA["password"]
        assert verify_password(user.password_hash, DATA["password"])
        assert user.clearance == "public"
        assert response.json()["clearance"] == "public"


def test_duplicate_login(setup):
    client, _ = setup
    assert client.post("/api/register", json=DATA).status_code == 201
    assert client.post("/api/register", json=DATA).status_code == 409


def test_weak_password(setup):
    client, _ = setup
    response = client.post("/api/register", json={"login": "student1", "password": "weak123"})
    assert response.status_code == 422
    assert "weak123" not in response.text


def test_allowed_access(setup):
    client, _ = setup
    headers = auth(client)
    response = client.get("/api/resources/1", headers=headers)
    assert response.status_code == 200
    assert response.json()["content"] == "available"


def test_denied_access(setup):
    client, _ = setup
    headers = auth(client)
    response = client.get("/api/resources/2", headers=headers)
    assert response.status_code == 403
    assert "hidden" not in response.text
    listing = client.get("/api/resources", headers=headers).json()
    assert [r["classification"] for r in listing] == ["public"]
    assert client.get("/api/resources/3", headers=headers).status_code == 403
    assert all(r["allowed"] for r in listing)
    assert all("content" not in r for r in listing)


def test_requires_authentication(setup):
    client, _ = setup
    assert client.get("/api/me").status_code == 401
    assert client.patch("/api/me", json={"display_name": "Guest"}).status_code == 401
    assert client.post("/api/me/password", json={"old_password": "Old12345!", "new_password": "New12345!"}).status_code == 401


def test_cannot_self_assign_clearance(setup):
    client, _ = setup
    assert client.post("/api/register", json={**DATA, "clearance": "secret"}).status_code == 422


def set_clearance(engine, level, login=DATA["login"]):
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.login == login))
        user.clearance = level
        db.commit()


@pytest.mark.parametrize("level,visible", [
    ("public", {1}), ("internal", {1, 3}), ("confidential", {1, 3, 4}),
    ("secret", {1, 2, 3, 4}),
])
def test_access_hierarchy(setup, level, visible):
    client, engine = setup
    headers = auth(client)
    set_clearance(engine, level)
    listing = client.get("/api/resources", headers=headers)
    assert listing.status_code == 200
    assert {r["id"] for r in listing.json()} == visible
    for resource_id in range(1, 5):
        status = client.get(f"/api/resources/{resource_id}", headers=headers).status_code
        assert status == (200 if resource_id in visible else 403)


def test_profile_update_and_avatar(setup):
    client, engine = setup
    headers = auth(client)
    image = io.BytesIO()
    Image.new("RGB", (20, 10), "#ff99cc").save(image, format="PNG")
    avatar = "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()
    response = client.patch("/api/me", headers=headers,
                            json={"display_name": "Pink Star", "avatar": avatar})
    assert response.status_code == 200
    current = client.get("/api/me", headers=headers).json()
    assert current["login"] == DATA["login"]
    assert current["display_name"] == "Pink Star"
    assert current["avatar"].startswith("data:image/jpeg;base64,")
    assert "password_hash" not in current
    removed = client.patch("/api/me", headers=headers, json={"display_name":"Pink Star","avatar":None})
    assert removed.status_code == 200
    assert removed.json()["avatar"] is None


def test_cannot_edit_login_or_clearance(setup):
    client, _ = setup
    headers = auth(client)
    for extra in ({"login": "changed"}, {"clearance": "secret"}):
        response = client.patch("/api/me", headers=headers, json={"display_name": "Pink", **extra})
        assert response.status_code == 422


def test_reject_invalid_avatar(setup):
    client, _ = setup
    headers = auth(client)
    for avatar in ("https://example.com/avatar.png", "data:image/png;base64,AAAA"):
        response = client.patch("/api/me", headers=headers, json={"display_name":"Pink","avatar":avatar})
        assert response.status_code == 422


def test_password_change_requires_old_password(setup):
    client, _ = setup
    headers = auth(client)
    response = client.post("/api/me/password", headers=headers,
                           json={"old_password":"Wrong123!", "new_password":"New2026!"})
    assert response.status_code == 403
    assert client.post("/api/login", json=DATA).status_code == 200


def test_password_change_rejects_weak_password(setup):
    client, _ = setup
    headers = auth(client)
    response = client.post("/api/me/password", headers=headers,
                           json={"old_password":DATA["password"], "new_password":"weak123"})
    assert response.status_code == 422
    assert "weak123" not in response.text


def test_password_change_success_revokes_sessions(setup):
    client, engine = setup
    headers = auth(client)
    response = client.post("/api/me/password", headers=headers,
                           json={"old_password":DATA["password"], "new_password":"New2026!"})
    assert response.status_code == 200
    assert client.get("/api/me", headers=headers).status_code == 401
    assert client.post("/api/login", json=DATA).status_code == 401
    assert client.post("/api/login", json={"login":DATA["login"],"password":"New2026!"}).status_code == 200
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.login == DATA["login"]))
        assert user.password_hash.startswith("$argon2id$")
        assert verify_password(user.password_hash, "New2026!")


def test_confidential_registry_is_filtered_and_contains_no_hash(setup):
    client, engine = setup
    headers = auth(client)
    assert client.get("/api/resources/4", headers=headers).status_code == 403
    for login,level in (("secretuser","secret"),("publicuser","public")):
        assert client.post("/api/register",json={"login":login,"password":"Example123!"}).status_code == 201
        set_clearance(engine,level,login)
    set_clearance(engine,"confidential")
    registry=client.get("/api/resources/4",headers=headers).json()["registry"]
    assert {row["login"] for row in registry} == {"student1","publicuser"}
    for row in registry:
        assert set(row) == {"login","display_name","clearance","created_at","password_status"}
    set_clearance(engine,"secret")
    registry=client.get("/api/resources/4",headers=headers).json()["registry"]
    assert "secretuser" not in {row["login"] for row in registry}


def test_guest_can_read_public_only(setup):
    client, _ = setup
    response = client.get("/api/resources")
    assert response.status_code == 200
    assert [r["classification"] for r in response.json()] == ["public"]
    assert client.get("/api/resources/1").json()["content"] == "available"
    for resource_id in (2, 3, 4):
        response = client.get(f"/api/resources/{resource_id}")
        assert response.status_code == 403
        assert "content" not in response.json()
        assert "registry" not in response.json()


def test_invalid_bearer_not_treated_as_guest(setup):
    client, _ = setup
    for header in ("Bearer fake-token", "Basic invalid"):
        response = client.get("/api/resources", headers={"Authorization": header})
        assert response.status_code == 401

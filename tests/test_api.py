import pytest

from app import create_app
from app.routes import ActiveUserRegistry
from app.security import hash_password, store_password, verify_password


@pytest.fixture()
def app(tmp_path):
    return create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "test.db"),
            "PASSWORDS_PATH": str(tmp_path / "passwords.txt"),
        }
    )


@pytest.fixture()
def client(app):
    return app.test_client()


def create_user(client, name="Alice", **extra):
    return client.post("/adduser", json={"name": name, **extra})


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_create_and_get_user(client):
    response = create_user(client, tags=["student", "student"])
    assert response.status_code == 201
    created = response.get_json()
    assert isinstance(created["id"], int)
    assert created["tags"] == ["student", "new"]

    response = client.get(f"/user/{created['id']}")
    assert response.status_code == 200
    assert response.get_json()["name"] == "Alice"


def test_user_not_found(client):
    response = client.get("/user/999999")
    assert response.status_code == 404
    assert response.get_json() == {"error": "not_found"}


@pytest.mark.parametrize(
    "payload",
    [None, [], {}, {"name": ""}, {"name": 42}, {"name": "x" * 101}],
)
def test_invalid_user_payload(client, payload):
    if payload is None:
        response = client.post("/adduser", data="not-json")
    else:
        response = client.post("/adduser", json=payload)
    assert response.status_code == 400


def test_invalid_tags(client):
    response = create_user(client, tags=["ok", ""])
    assert response.status_code == 400


def test_sql_injection_is_stored_as_plain_text(client):
    malicious_name = "'); DROP TABLE users; --"
    response = create_user(client, name=malicious_name)
    assert response.status_code == 201
    user_id = response.get_json()["id"]

    assert client.get(f"/user/{user_id}").get_json()["name"] == malicious_name
    assert create_user(client, name="Still works").status_code == 201


def test_activate_is_idempotent(client):
    user_id = create_user(client).get_json()["id"]
    first = client.post(f"/activate/{user_id}")
    second = client.get(f"/activate/{user_id}")
    assert first.status_code == 200
    assert second.get_json()["active"] == [user_id]
    assert client.post("/activate/999999").status_code == 404


def test_active_registry_is_bounded():
    registry = ActiveUserRegistry(max_size=3)
    for user_id in range(5):
        registry.add(user_id)
    assert registry.snapshot() == [2, 3, 4]


def test_slow_and_wrong_routes(client):
    assert client.get("/slow").status_code == 202
    response = client.get("/wrong")
    assert response.status_code == 500
    assert response.get_json()["detail"] == "division by zero"


def test_method_not_allowed_is_json(client):
    response = client.get("/adduser")
    assert response.status_code == 405
    assert response.get_json() == {"error": "method_not_allowed"}


def test_password_hashing_and_storage(tmp_path):
    encoded = hash_password("secret", iterations=1_000)
    assert "secret" not in encoded
    assert verify_password("secret", encoded)
    assert not verify_password("wrong", encoded)
    assert not verify_password("secret", "malformed")

    path = tmp_path / "passwords.txt"
    store_password(1, "another-secret", path)
    stored = path.read_text(encoding="utf-8")
    assert stored.startswith("1:pbkdf2_sha256$")
    assert "another-secret" not in stored

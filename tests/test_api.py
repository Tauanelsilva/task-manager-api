import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("TASKS_DB", str(tmp_path / "tasks.db"))
    monkeypatch.setenv("TASKS_JWT_SECRET", "test-secret-with-enough-length-32b")
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


def auth(client: TestClient, email: str = "tauane@example.com") -> dict:
    response = client.post(
        "/auth/register", json={"email": email, "password": "segredo123"}
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_rejects_short_password(client):
    response = client.post(
        "/auth/register", json={"email": "a@b.com", "password": "curta"}
    )
    assert response.status_code == 422


def test_duplicate_email(client):
    auth(client)
    response = client.post(
        "/auth/register", json={"email": "tauane@example.com", "password": "segredo123"}
    )
    assert response.status_code == 409


def test_login_and_task_flow(client):
    auth(client, "ana@example.com")
    login = client.post(
        "/auth/login", json={"email": "ana@example.com", "password": "segredo123"}
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['token']}"}

    created = client.post("/tasks", json={"title": "  Estudar fila  "}, headers=headers)
    assert created.status_code == 201
    assert created.json()["title"] == "Estudar fila"
    task_id = created.json()["id"]

    updated = client.patch(
        f"/tasks/{task_id}", json={"status": "doing"}, headers=headers
    )
    assert updated.json()["status"] == "doing"

    listing = client.get("/tasks?status=doing", headers=headers)
    assert [item["id"] for item in listing.json()] == [task_id]

    assert client.delete(f"/tasks/{task_id}", headers=headers).status_code == 204
    assert client.get("/tasks", headers=headers).json() == []


def test_tasks_are_private_between_users(client):
    first = auth(client, "uma@example.com")
    created = client.post("/tasks", json={"title": "Minha"}, headers=first)
    task_id = created.json()["id"]
    second = auth(client, "outra@example.com")

    assert client.get("/tasks", headers=second).json() == []
    assert client.delete(f"/tasks/{task_id}", headers=second).status_code == 404
    assert client.get("/tasks", headers=first).json()[0]["title"] == "Minha"


def test_missing_token(client):
    assert client.get("/tasks").status_code == 401


def test_invalid_token(client):
    response = client.get("/tasks", headers={"Authorization": "Bearer nao-e-jwt"})
    assert response.status_code == 401

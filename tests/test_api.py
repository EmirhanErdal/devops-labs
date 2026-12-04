import pytest

from app import facts


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_list_users(client):
    names = [u["name"] for u in client.get("/users").get_json()["data"]]
    assert names == ["alice", "bob", "carol"]


def test_get_user(client):
    assert client.get("/users/bob").get_json()["data"] == {"name": "bob", "age": 27, "city": "Riverside"}
    assert client.get("/users/nobody").status_code == 404


def test_add_and_delete_user(client):
    resp = client.post("/users", json={"name": "dave", "age": 41, "city": "Hillview"})
    assert resp.status_code == 201
    assert client.get("/users/dave").status_code == 200
    assert "Hillview" in client.get("/cities").get_json()["data"]

    assert client.delete("/users/dave").status_code == 204
    assert client.get("/users/dave").status_code == 404
    assert client.delete("/users/dave").status_code == 404


def test_add_duplicate_user(client):
    assert client.post("/users", json={"name": "alice", "age": 30, "city": "Springfield"}).status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": "eve", "age": "old", "city": "Springfield"},
        {"name": "", "age": 20, "city": "Springfield"},
        {"name": "eve", "age": 200, "city": "Springfield"},
    ],
)
def test_add_user_validation(client, body):
    assert client.post("/users", json=body).status_code == 400


def test_cities(client):
    assert client.get("/cities").get_json()["data"] == ["Lakeside", "Riverside", "Springfield"]


def test_cat_facts(client, monkeypatch):
    monkeypatch.setattr(facts, "cat_facts", lambda n: [f"fact {i}" for i in range(n)])
    assert client.get("/facts/cats?count=3").get_json()["data"] == ["fact 0", "fact 1", "fact 2"]
    assert client.get("/facts/cats?count=0").status_code == 400
    assert client.get("/facts/cats?count=abc").status_code == 400


def test_upstream_failure_returns_502(client, monkeypatch):
    def boom(*_args):
        raise facts.UpstreamError("down")

    monkeypatch.setattr(facts, "random_fact", boom)
    assert client.get("/facts/random").status_code == 502

from fastapi.testclient import TestClient

from sunke.api.app import create_app


def test_health() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_languages_lists_speakable_languages_in_their_own_script() -> None:
    client = TestClient(create_app())
    response = client.get("/languages")
    assert response.status_code == 200
    by_id = {item["id"]: item for item in response.json()}
    assert by_id["hi"]["name"] == "हिन्दी"
    assert by_id["ta"]["name"] == "தமிழ்"
    assert "ur" not in by_id

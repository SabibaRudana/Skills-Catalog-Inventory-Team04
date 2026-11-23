# API tests for the catalog routes, using InMemorySkillDAO through a
# dependency override so these tests do not need PostgreSQL running.

import pytest
from fastapi.testclient import TestClient

from app.catalog.controller import get_catalog_service
from app.catalog.dao import InMemorySkillDAO
from app.catalog.service import CatalogService
from app.main import app


@pytest.fixture
def client():
    service = CatalogService(InMemorySkillDAO())
    app.dependency_overrides[get_catalog_service] = lambda: service
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_create_skill_returns_201(client):
    response = client.post("/api/skills", json={"skillName": "Data Analysis", "skillType": "Technology"})

    assert response.status_code == 201
    body = response.json()
    assert body["skillName"] == "Data Analysis"
    assert body["status"] == "Approved"
    assert body["resourceCount"] == 0


def test_create_skill_duplicate_name_returns_409(client):
    client.post("/api/skills", json={"skillName": "Java", "skillType": "Technology"})

    response = client.post("/api/skills", json={"skillName": "Java", "skillType": "Technology"})

    assert response.status_code == 409
    assert response.json() == {
        "error": "DUPLICATE_NAME",
        "message": "A skill named Java already exists. Edit the existing skill instead.",
    }


def test_get_skill_not_found_returns_404(client):
    response = client.get("/api/skills/999")

    assert response.status_code == 404
    assert response.json()["error"] == "NOT_FOUND"


def test_update_skill_not_found_returns_404(client):
    response = client.put(
        "/api/skills/999", json={"skillName": "Java", "skillType": "Technology", "status": "Approved"}
    )

    assert response.status_code == 404


def test_get_catalog_returns_200_grouped_by_type(client):
    client.post("/api/skills", json={"skillName": "Java", "skillType": "Technology"})

    response = client.get("/api/skills")

    assert response.status_code == 200
    groups = response.json()
    assert groups[0]["skillType"] == "Technology"
    assert groups[0]["skills"][0]["skillName"] == "Java"

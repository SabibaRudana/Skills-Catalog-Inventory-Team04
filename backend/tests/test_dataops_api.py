# API tests for the Business Operations import/export routes, using
# InMemoryDataOpsDAO through a dependency override so these tests do not
# need PostgreSQL running.

import pytest
from fastapi.testclient import TestClient

from app.catalog.models import SkillType
from app.dataops.controller import get_dataops_service
from app.dataops.dao import InMemoryDataOpsDAO
from app.dataops.service import DataOpsService
from app.main import app


@pytest.fixture
def client():
    dao = InMemoryDataOpsDAO()
    service = DataOpsService(dao)

    dao.add_person(1, "Kamryn Villa")
    dao.add_skill("Java", SkillType.TECHNOLOGY.value)

    app.dependency_overrides[get_dataops_service] = lambda: service
    yield TestClient(app), dao
    app.dependency_overrides.clear()


def test_import_skills_returns_200(client):
    test_client, _ = client
    file_content = b"Skill name,Skill type\nData Analysis,Technology\n"

    response = test_client.post(
        "/api/imports/skills",
        files={"file": ("skills.csv", file_content, "text/csv")},
    )

    assert response.status_code == 200
    assert response.json() == {"added": 1, "skipped": 0, "rejected": []}


def test_import_skills_missing_column_returns_422(client):
    test_client, _ = client
    file_content = b"Skill name\nJava\n"

    response = test_client.post(
        "/api/imports/skills",
        files={"file": ("skills.csv", file_content, "text/csv")},
    )

    assert response.status_code == 422
    assert response.json()["error"] == "MISSING_COLUMN"


def test_import_skills_unsupported_file_returns_422(client):
    test_client, _ = client

    response = test_client.post(
        "/api/imports/skills",
        files={"file": ("skills.txt", b"Skill name,Skill type\nJava,Technology", "text/plain")},
    )

    assert response.status_code == 422
    assert response.json()["error"] == "UNSUPPORTED_FILE"


def test_import_resource_skills_returns_200(client):
    test_client, _ = client
    file_content = b"Person name,Skill name\nKamryn Villa,Java\n"

    response = test_client.post(
        "/api/imports/resource-skills",
        files={"file": ("resource-skills.csv", file_content, "text/csv")},
    )

    assert response.status_code == 200
    assert response.json() == {"added": 1, "skipped": 0, "rejected": []}


def test_export_skills_catalog_returns_200_csv(client):
    test_client, _ = client

    response = test_client.get("/api/exports/skills-catalog")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="skills-catalog.csv"'
    assert response.text.splitlines() == ["Skill name,Skill type,Status", "Java,Technology,Approved"]


def test_export_skills_inventory_returns_200_csv(client):
    test_client, _ = client

    response = test_client.get("/api/exports/skills-inventory")

    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'attachment; filename="skills-inventory.csv"'
    assert response.text.splitlines() == ["Person name,Skill name,Status"]


def test_export_bad_status_returns_422(client):
    test_client, _ = client

    response = test_client.get("/api/exports/skills-catalog", params={"status": "Deleted"})

    assert response.status_code == 422
    assert response.json()["error"] == "INVALID_STATUS"

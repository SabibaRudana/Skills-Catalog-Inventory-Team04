# API tests for the Organizational Leader routes, using InMemoryOrgViewDAO
# through a dependency override so these tests do not need PostgreSQL
# running.

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.orgview.controller import get_orgview_service
from app.orgview.dao import InMemoryOrgViewDAO
from app.orgview.service import OrgViewService


@pytest.fixture
def setup():
    dao = InMemoryOrgViewDAO()
    dao.add_organization(1, "IT Support Services")
    dao.add_person(1, "Monica Sullivan", organization_id=1)
    dao.add_person(2, "Eva McPherson", organization_id=1, manager_person_id=1)
    java = dao.add_skill("Java", "Technology")
    dao.add_person_skill(2, java.skill_id, "Approved")
    app.dependency_overrides[get_orgview_service] = lambda: OrgViewService(dao)
    yield TestClient(app), dao, java
    app.dependency_overrides.clear()


def test_get_org_skills_returns_200(setup):
    client, _, java = setup
    response = client.get("/api/leaders/1/skills")
    assert response.status_code == 200
    body = response.json()
    assert body["organizationName"] == "IT Support Services"
    assert body["peopleCount"] == 2
    assert body["skills"] == [
        {"skillId": java.skill_id, "skillName": "Java", "skillType": "Technology", "peopleCount": 1}
    ]


def test_get_org_skills_unknown_person_returns_404(setup):
    client, _, _ = setup
    response = client.get("/api/leaders/999/skills")
    assert response.status_code == 404
    assert response.json()["error"] == "NOT_FOUND"


def test_get_people_with_skill_returns_200(setup):
    client, _, java = setup
    response = client.get(f"/api/leaders/1/skills/{java.skill_id}/people")
    assert response.status_code == 200
    body = response.json()
    assert body["skillName"] == "Java"
    assert body["peopleCount"] == 1
    assert body["people"] == [
        {"personId": 2, "personName": "Eva McPherson", "managerName": "Monica Sullivan"}
    ]


def test_get_people_with_skill_unknown_skill_returns_404(setup):
    client, _, _ = setup
    response = client.get("/api/leaders/1/skills/999/people")
    assert response.status_code == 404
    assert response.json()["error"] == "NOT_FOUND"


def test_get_people_with_skill_canceled_skill_returns_404(setup):
    client, dao, _ = setup
    canceled = dao.add_skill("Old Tool", "Technology", status="Canceled")
    response = client.get(f"/api/leaders/1/skills/{canceled.skill_id}/people")
    assert response.status_code == 404
    assert response.json()["error"] == "NOT_FOUND"

# API tests for the Resource Manager routes, using InMemoryTeamDAO through
# a dependency override so these tests do not need PostgreSQL running.

import pytest
from fastapi.testclient import TestClient

from app.catalog.models import PersonSkill, PersonSkillStatus, SkillType
from app.main import app
from app.team.controller import get_team_dao, get_team_service
from app.team.dao import InMemoryTeamDAO
from app.team.service import TeamService


@pytest.fixture
def client():
    dao = InMemoryTeamDAO()
    service = TeamService(dao)

    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)

    app.dependency_overrides[get_team_service] = lambda: service
    app.dependency_overrides[get_team_dao] = lambda: dao
    yield TestClient(app), dao, java
    app.dependency_overrides.clear()


def test_get_team_returns_200(client):
    test_client, _, _ = client

    response = test_client.get("/api/managers/8/team")

    assert response.status_code == 200
    assert response.json() == [
        {"personId": 1, "personName": "Kamryn Villa", "approvedCount": 0, "pendingCount": 0}
    ]


def test_get_team_unknown_manager_returns_404(client):
    test_client, _, _ = client

    response = test_client.get("/api/managers/999/team")

    assert response.status_code == 404
    assert response.json()["error"] == "NOT_FOUND"


def test_get_member_skills_not_a_direct_report_returns_403(client):
    test_client, dao, _ = client
    dao.add_person(50, "Someone Else", manager_person_id=999)

    response = test_client.get("/api/managers/8/team/50/skills")

    assert response.status_code == 403
    assert response.json()["error"] == "NOT_DIRECT_REPORT"


def test_add_skill_returns_201(client):
    test_client, _, java = client

    response = test_client.post("/api/managers/8/team/1/skills", json={"skillId": java.skill_id})

    assert response.status_code == 201
    body = response.json()
    assert body["skillName"] == "Java"
    assert body["status"] == "Approved"


def test_add_skill_already_approved_returns_409(client):
    test_client, _, java = client
    test_client.post("/api/managers/8/team/1/skills", json={"skillId": java.skill_id})

    response = test_client.post("/api/managers/8/team/1/skills", json={"skillId": java.skill_id})

    assert response.status_code == 409
    assert response.json()["error"] == "ALREADY_APPROVED"


def test_change_status_invalid_change_returns_409(client):
    test_client, dao, java = client
    dao.save_person_skill(
        PersonSkill(person_id=1, skill_id=java.skill_id, status=PersonSkillStatus.APPROVED.value)
    )

    response = test_client.put(
        f"/api/managers/8/team/1/skills/{java.skill_id}", json={"status": "Approved"}
    )

    assert response.status_code == 409
    assert response.json()["error"] == "INVALID_CHANGE"


def test_change_status_missing_row_returns_404(client):
    test_client, _, java = client

    response = test_client.put(
        f"/api/managers/8/team/1/skills/{java.skill_id}", json={"status": "Approved"}
    )

    assert response.status_code == 404


def test_get_pending_requests_returns_200(client):
    test_client, dao, java = client
    dao.save_person_skill(
        PersonSkill(person_id=1, skill_id=java.skill_id, status=PersonSkillStatus.REQUESTED.value)
    )

    response = test_client.get("/api/managers/8/pending-requests")

    assert response.status_code == 200
    body = response.json()
    assert body == [
        {
            "personId": 1,
            "personName": "Kamryn Villa",
            "skillId": java.skill_id,
            "skillName": "Java",
            "skillType": "Technology",
        }
    ]

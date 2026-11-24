# API tests for the My Skills and Browse Skills routes, using the
# in-memory DAOs through dependency overrides so these tests do not need
# PostgreSQL running.

import pytest
from fastapi.testclient import TestClient

from app.catalog.dao import InMemorySkillDAO
from app.catalog.models import PersonSkill, PersonSkillStatus, Skill, SkillType
from app.myskills.controller import get_myskills_service, get_skill_dao
from app.myskills.dao import InMemoryPersonSkillDAO
from app.myskills.service import MySkillsService
from app.main import app


@pytest.fixture
def client():
    skill_dao = InMemorySkillDAO()
    person_skill_dao = InMemoryPersonSkillDAO()
    service = MySkillsService(skill_dao, person_skill_dao)

    person_skill_dao.add_person(1, "Alex Morgan")
    skill_dao.save(Skill(skill_name="Java", skill_type=SkillType.TECHNOLOGY.value, status="Approved"))

    app.dependency_overrides[get_myskills_service] = lambda: service
    app.dependency_overrides[get_skill_dao] = lambda: skill_dao
    yield TestClient(app), skill_dao, person_skill_dao
    app.dependency_overrides.clear()


def test_get_people_returns_200(client):
    test_client, _, _ = client

    response = test_client.get("/api/people")

    assert response.status_code == 200
    assert response.json() == [{"personId": 1, "personName": "Alex Morgan", "isAdmin": False, "isManager": False}]


def test_get_people_includes_is_admin_and_sorts_by_name(client):
    test_client, _, person_skill_dao = client
    person_skill_dao.add_person(2, "Zoe Baker")
    person_skill_dao.add_person(3, "Monica Sullivan", is_admin=1)

    response = test_client.get("/api/people")

    assert response.status_code == 200
    body = response.json()
    assert [p["personName"] for p in body] == ["Alex Morgan", "Monica Sullivan", "Zoe Baker"]
    assert body[1]["isAdmin"] is True
    assert body[0]["isAdmin"] is False


def test_get_my_skills_unknown_person_returns_404(client):
    test_client, _, _ = client

    response = test_client.get("/api/people/999/skills")

    assert response.status_code == 404
    assert response.json()["error"] == "NOT_FOUND"


def test_browse_skills_returns_200(client):
    test_client, _, _ = client

    response = test_client.get("/api/browse-skills", params={"personId": 1})

    assert response.status_code == 200
    body = response.json()
    assert body[0]["skillName"] == "Java"
    assert body[0]["myStatus"] is None


def test_request_skill_returns_201(client):
    test_client, skill_dao, _ = client
    java = skill_dao.find_by_name("Java")

    response = test_client.post("/api/people/1/skills", json={"skillId": java.skill_id})

    assert response.status_code == 201
    body = response.json()
    assert body["skillName"] == "Java"
    assert body["status"] == "Requested"


def test_request_skill_already_on_profile_returns_409(client):
    test_client, skill_dao, _ = client
    java = skill_dao.find_by_name("Java")
    test_client.post("/api/people/1/skills", json={"skillId": java.skill_id})

    response = test_client.post("/api/people/1/skills", json={"skillId": java.skill_id})

    assert response.status_code == 409
    assert response.json()["error"] == "ALREADY_ON_PROFILE"


def test_cancel_request_returns_200(client):
    test_client, skill_dao, _ = client
    java = skill_dao.find_by_name("Java")
    test_client.post("/api/people/1/skills", json={"skillId": java.skill_id})

    response = test_client.put(f"/api/people/1/skills/{java.skill_id}/cancel")

    assert response.status_code == 200
    assert response.json()["status"] == "Canceled"


def test_cancel_request_missing_row_returns_404(client):
    test_client, skill_dao, _ = client
    java = skill_dao.find_by_name("Java")

    response = test_client.put(f"/api/people/1/skills/{java.skill_id}/cancel")

    assert response.status_code == 404
    assert response.json()["error"] == "NOT_FOUND"


def test_cancel_request_on_approved_skill_returns_409(client):
    test_client, skill_dao, person_skill_dao = client
    java = skill_dao.find_by_name("Java")

    person_skill_dao.save_person_skill(
        PersonSkill(person_id=1, skill_id=java.skill_id, status=PersonSkillStatus.APPROVED.value)
    )

    response = test_client.put(f"/api/people/1/skills/{java.skill_id}/cancel")

    assert response.status_code == 409
    assert response.json()["error"] == "CANNOT_CANCEL"

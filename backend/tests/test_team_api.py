# API tests for the Resource Manager routes, using InMemoryTeamDAO through a
# dependency override so these tests do not need PostgreSQL running.

import pytest
from fastapi.testclient import TestClient

from app.catalog.models import PersonSkill, SkillStatus, SkillType
from app.main import app
from app.team.controller import get_team_service
from app.team.dao import InMemoryTeamDAO
from app.team.service import TeamService


@pytest.fixture
def setup():
    dao = InMemoryTeamDAO()
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    dao.add_person(50, "Someone Else", manager_person_id=999)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    app.dependency_overrides[get_team_service] = lambda: TeamService(dao)
    yield TestClient(app), dao, java
    app.dependency_overrides.clear()


def give(dao, person_id, skill, status):
    dao.save_person_skill(PersonSkill(person_id=person_id, skill_id=skill.skill_id, status=status))


def test_get_team(setup):
    client, _, _ = setup
    response = client.get("/api/managers/8/team")
    assert response.status_code == 200
    assert response.json() == [{"personId": 1, "personName": "Kamryn Villa", "department": None,
                                "approvedCount": 0, "pendingCount": 0}]


def test_get_team_unknown_manager_returns_404(setup):
    client, _, _ = setup
    assert client.get("/api/managers/12345/team").json()["error"] == "NOT_FOUND"


def test_member_not_on_team_returns_403(setup):
    client, _, _ = setup
    response = client.get("/api/managers/8/team/50/skills")
    assert response.status_code == 403
    assert response.json()["error"] == "NOT_DIRECT_REPORT"


def test_add_skill_returns_201_with_proficiency(setup):
    client, _, java = setup
    response = client.post("/api/managers/8/team/1/skills", json={"skillId": java.skill_id, "proficiency": 2})
    assert response.status_code == 201
    assert (response.json()["status"], response.json()["proficiencyName"]) == ("Approved", "Intermediate")


def test_add_skill_twice_returns_409(setup):
    client, _, java = setup
    client.post("/api/managers/8/team/1/skills", json={"skillId": java.skill_id})
    response = client.post("/api/managers/8/team/1/skills", json={"skillId": java.skill_id})
    assert (response.status_code, response.json()["error"]) == (409, "ALREADY_APPROVED")


def test_add_skill_already_requested_returns_409(setup):
    client, dao, java = setup
    give(dao, 1, java, "Requested")
    response = client.post("/api/managers/8/team/1/skills", json={"skillId": java.skill_id})
    assert response.json()["error"] == "REQUEST_PENDING"


def test_add_skill_bad_proficiency_returns_422(setup):
    client, _, java = setup
    response = client.post("/api/managers/8/team/1/skills", json={"skillId": java.skill_id, "proficiency": 9})
    assert (response.status_code, response.json()["error"]) == (422, "INVALID_PROFICIENCY")


def test_reject_with_note(setup):
    client, dao, java = setup
    give(dao, 1, java, "Requested")
    response = client.put(f"/api/managers/8/team/1/skills/{java.skill_id}",
                          json={"status": "Canceled", "note": "Please add project evidence"})
    assert response.status_code == 200
    assert response.json()["reviewNote"] == "Please add project evidence"


def test_status_other_than_approved_or_canceled_returns_422(setup):
    client, dao, java = setup
    give(dao, 1, java, "Approved")
    response = client.put(f"/api/managers/8/team/1/skills/{java.skill_id}", json={"status": "Requested"})
    assert response.status_code == 422


def test_invalid_change_returns_409(setup):
    client, dao, java = setup
    give(dao, 1, java, "Approved")
    response = client.put(f"/api/managers/8/team/1/skills/{java.skill_id}", json={"status": "Approved"})
    assert (response.status_code, response.json()["error"]) == (409, "INVALID_CHANGE")


def test_approve_skill_canceled_in_catalog_returns_409(setup):
    client, dao, java = setup
    give(dao, 1, java, "Requested")
    java.status = SkillStatus.CANCELED.value
    response = client.put(f"/api/managers/8/team/1/skills/{java.skill_id}", json={"status": "Approved"})
    assert (response.status_code, response.json()["error"]) == (409, "SKILL_RETIRED")


def test_missing_row_returns_404(setup):
    client, _, java = setup
    response = client.put(f"/api/managers/8/team/1/skills/{java.skill_id}", json={"status": "Approved"})
    assert response.status_code == 404


def test_change_proficiency(setup):
    client, dao, java = setup
    give(dao, 1, java, "Approved")
    response = client.put(f"/api/managers/8/team/1/skills/{java.skill_id}/proficiency", json={"proficiency": 3})
    assert response.json()["proficiencyName"] == "Expert"


def test_pending_requests(setup):
    client, dao, java = setup
    give(dao, 1, java, "Requested")
    body = client.get("/api/managers/8/pending-requests").json()
    assert [(r["personName"], r["skillName"], r["status"]) for r in body] == [("Kamryn Villa", "Java", "Requested")]


def test_bulk_decisions(setup):
    client, dao, java = setup
    give(dao, 1, java, "Requested")
    response = client.post("/api/managers/8/pending-requests/decisions", json={
        "requests": [{"personId": 1, "skillId": java.skill_id}, {"personId": 50, "skillId": java.skill_id}],
        "status": "Canceled", "note": "Not this quarter",
    })
    assert response.status_code == 200
    assert (len(response.json()["done"]), len(response.json()["failed"])) == (1, 1)


def test_find_by_skill(setup):
    client, dao, java = setup
    give(dao, 1, java, "Approved")
    body = client.get(f"/api/managers/8/find-by-skill?skillId={java.skill_id}").json()
    assert [p["personName"] for p in body["people"]] == ["Kamryn Villa"]


def test_people_list_marks_managers(setup):
    client, _, _ = setup
    app.dependency_overrides.clear()
    from app.myskills.controller import get_myskills_service
    from app.myskills.service import MySkillsService
    from app.catalog.dao import InMemorySkillDAO
    from app.myskills.dao import InMemoryPersonSkillDAO
    from app.myskills.models import Person

    people_dao = InMemoryPersonSkillDAO()
    people_dao._people += [Person(person_id=8, person_name="Brantley Whitney", is_admin=0),
                           Person(person_id=1, person_name="Kamryn Villa", is_admin=0, manager_person_id=8)]
    app.dependency_overrides[get_myskills_service] = lambda: MySkillsService(InMemorySkillDAO(), people_dao)

    body = {p["personId"]: p["isManager"] for p in client.get("/api/people").json()}

    assert body == {8: True, 1: False}

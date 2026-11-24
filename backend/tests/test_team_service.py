# Unit tests for TeamService, using InMemoryTeamDAO so no database is needed.

import pytest

from app.catalog.models import PersonSkill, PersonSkillStatus, SkillStatus, SkillType
from app.catalog.service import SkillNotFoundError
from app.myskills.service import PersonNotFoundError, PersonSkillNotFoundError
from app.team.dao import InMemoryTeamDAO
from app.team.service import (
    AlreadyApprovedError,
    InvalidStatusChangeError,
    NotDirectReportError,
    TeamService,
)


@pytest.fixture
def dao():
    return InMemoryTeamDAO()


@pytest.fixture
def service(dao):
    return TeamService(dao)


def add_person_skill(dao, person_id, skill_id, status):
    return dao.save_person_skill(PersonSkill(person_id=person_id, skill_id=skill_id, status=status))


def test_list_team_shows_only_direct_reports_with_counts(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    dao.add_person(2, "Clay Li", manager_person_id=8)
    dao.add_person(99, "Someone Further Down", manager_person_id=1)  # reports to Kamryn, not Brantley

    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    scrum = dao.add_skill("Scrum Master", SkillType.KNOWLEDGE.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)
    add_person_skill(dao, 1, scrum.skill_id, PersonSkillStatus.REQUESTED.value)

    team = service.list_team(8, search=None)

    assert [p["personName"] for p in team] == ["Clay Li", "Kamryn Villa"]
    kamryn = next(p for p in team if p["personName"] == "Kamryn Villa")
    assert kamryn["approvedCount"] == 1
    assert kamryn["pendingCount"] == 1


def test_list_team_unknown_manager_raises(service):
    with pytest.raises(PersonNotFoundError):
        service.list_team(999, search=None)


def test_list_team_search_ignores_capital_letters_and_only_counts_approved(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    dao.add_person(2, "Clay Li", manager_person_id=8)

    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)
    add_person_skill(dao, 2, java.skill_id, PersonSkillStatus.REQUESTED.value)  # not Approved yet

    team = service.list_team(8, search="JAVA")

    assert [p["personName"] for p in team] == ["Kamryn Villa"]


def test_get_member_skills_for_a_direct_report(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)

    result = service.get_member_skills(8, 1)

    assert result["personName"] == "Kamryn Villa"
    assert result["skills"] == [
        {"skillId": java.skill_id, "skillName": "Java", "skillType": "Technology", "status": "Approved"}
    ]


def test_get_member_skills_not_a_direct_report_raises(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(50, "Someone Else", manager_person_id=999)

    with pytest.raises(NotDirectReportError):
        service.get_member_skills(8, 50)


def test_get_member_skills_unknown_person_raises(service, dao):
    dao.add_person(8, "Brantley Whitney")

    with pytest.raises(PersonNotFoundError):
        service.get_member_skills(8, 999)


def test_add_a_new_skill_creates_approved_row(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)

    row = service.add_skill(8, 1, java.skill_id)

    assert row.status == "Approved"


def test_add_skill_to_a_canceled_row_sets_approved(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.CANCELED.value)

    row = service.add_skill(8, 1, java.skill_id)

    assert row.status == "Approved"


def test_add_skill_to_a_requested_row_sets_approved(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.REQUESTED.value)

    row = service.add_skill(8, 1, java.skill_id)

    assert row.status == "Approved"


def test_add_an_already_approved_skill_raises(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)

    with pytest.raises(AlreadyApprovedError):
        service.add_skill(8, 1, java.skill_id)


def test_add_a_canceled_catalog_skill_raises(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    eccp = dao.add_skill("ECCP", SkillType.TECHNOLOGY.value, status=SkillStatus.CANCELED.value)

    with pytest.raises(SkillNotFoundError):
        service.add_skill(8, 1, eccp.skill_id)


def test_add_skill_not_a_direct_report_raises(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(50, "Someone Else", manager_person_id=999)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)

    with pytest.raises(NotDirectReportError):
        service.add_skill(8, 50, java.skill_id)


@pytest.mark.parametrize(
    "from_status,to_status",
    [
        (PersonSkillStatus.REQUESTED.value, PersonSkillStatus.APPROVED.value),
        (PersonSkillStatus.REQUESTED.value, PersonSkillStatus.CANCELED.value),
        (PersonSkillStatus.APPROVED.value, PersonSkillStatus.CANCELED.value),
        (PersonSkillStatus.CANCELED.value, PersonSkillStatus.APPROVED.value),
    ],
)
def test_each_allowed_status_change(service, dao, from_status, to_status):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, from_status)

    row = service.change_status(8, 1, java.skill_id, to_status)

    assert row.status == to_status


def test_disallowed_status_change_raises(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)

    with pytest.raises(InvalidStatusChangeError):
        service.change_status(8, 1, java.skill_id, PersonSkillStatus.REQUESTED.value)


def test_change_status_missing_row_raises(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)

    with pytest.raises(PersonSkillNotFoundError):
        service.change_status(8, 1, java.skill_id, PersonSkillStatus.APPROVED.value)


def test_list_pending_only_has_requested_skills_from_direct_reports(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)
    dao.add_person(50, "Someone Else", manager_person_id=999)

    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    scrum = dao.add_skill("Scrum Master", SkillType.KNOWLEDGE.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.REQUESTED.value)
    add_person_skill(dao, 1, scrum.skill_id, PersonSkillStatus.APPROVED.value)  # not pending
    add_person_skill(dao, 50, java.skill_id, PersonSkillStatus.REQUESTED.value)  # not a direct report

    pending = service.list_pending(8)

    assert len(pending) == 1
    assert pending[0]["personName"] == "Kamryn Villa"
    assert pending[0]["skillName"] == "Java"


def test_list_assignable_skills_excludes_requested_and_approved(service, dao):
    dao.add_person(8, "Brantley Whitney")
    dao.add_person(1, "Kamryn Villa", manager_person_id=8)

    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    scrum = dao.add_skill("Scrum Master", SkillType.KNOWLEDGE.value)
    qa = dao.add_skill("QA Testing", SkillType.KNOWLEDGE.value)
    eccp = dao.add_skill("ECCP", SkillType.TECHNOLOGY.value, status=SkillStatus.CANCELED.value)

    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)
    add_person_skill(dao, 1, scrum.skill_id, PersonSkillStatus.REQUESTED.value)

    assignable = service.list_assignable_skills(8, 1)

    assert [s["skillName"] for s in assignable] == ["QA Testing"]

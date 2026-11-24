# Unit tests for TeamService (Resource Manager), using InMemoryTeamDAO so no
# database is needed. Started from the earlier resource-manager branch.

import pytest

from app.catalog.models import PersonSkill, SkillStatus, SkillType
from app.catalog.service import SkillNotFoundError
from app.myskills.service import PersonNotFoundError, PersonSkillNotFoundError
from app.team.dao import InMemoryTeamDAO
from app.team.service import (
    AlreadyApprovedError,
    InvalidProficiencyError,
    InvalidStatusChangeError,
    NotDirectReportError,
    RequestPendingError,
    SkillRetiredError,
    TeamService,
)


@pytest.fixture
def dao():
    dao = InMemoryTeamDAO()
    dao.add_organization(1, "Distribution Engineering")
    dao.add_person(8, "Brantley Whitney", organization_id=1)
    dao.add_person(1, "Kamryn Villa", manager_person_id=8, organization_id=1)
    dao.add_person(2, "Clay Li", manager_person_id=8, organization_id=1)
    dao.add_person(50, "Someone Else", manager_person_id=999)
    return dao


@pytest.fixture
def service(dao):
    return TeamService(dao)


@pytest.fixture
def java(dao):
    return dao.add_skill("Java", SkillType.TECHNOLOGY.value)


def give(dao, person_id, skill, status, proficiency=1, note=None):
    return dao.save_person_skill(PersonSkill(person_id=person_id, skill_id=skill.skill_id, status=status,
                                             proficiency=proficiency, employee_note=note))


# ---------- RM-01 My Team ----------

def test_list_team_shows_only_direct_reports_with_counts_and_department(service, dao, java):
    scrum = dao.add_skill("Scrum Master", SkillType.KNOWLEDGE.value)
    dao.add_person(99, "Further Down", manager_person_id=1)
    give(dao, 1, java, "Approved")
    give(dao, 1, scrum, "Requested")

    team = service.list_team(8)

    assert [p["personName"] for p in team] == ["Clay Li", "Kamryn Villa"]
    kamryn = team[1]
    assert (kamryn["approvedCount"], kamryn["pendingCount"]) == (1, 1)
    assert kamryn["department"] == "Distribution Engineering"


def test_list_team_with_no_reports_is_empty(service):
    assert service.list_team(1) == []


def test_list_team_unknown_manager_raises(service):
    with pytest.raises(PersonNotFoundError):
        service.list_team(12345)


def test_list_team_search_ignores_capitals_and_only_counts_approved(service, dao, java):
    give(dao, 1, java, "Approved")
    give(dao, 2, java, "Requested")

    assert [p["personName"] for p in service.list_team(8, search="JAVA")] == ["Kamryn Villa"]


# ---------- RM-02 profile ----------

def test_member_skills_include_status_proficiency_and_notes(service, dao, java):
    give(dao, 1, java, "Requested", proficiency=2, note="Used in capstone")

    result = service.get_member_skills(8, 1)

    assert result["personName"] == "Kamryn Villa"
    skill = result["skills"][0]
    assert (skill["skillName"], skill["status"], skill["proficiencyName"]) == ("Java", "Requested", "Intermediate")
    assert skill["employeeNote"] == "Used in capstone"
    assert [level["name"] for level in skill["levels"]] == ["Beginner", "Intermediate", "Expert"]


def test_member_skills_show_when_a_skill_is_canceled_in_the_catalog(service, dao):
    eccp = dao.add_skill("ECCP", SkillType.TECHNOLOGY.value, status=SkillStatus.CANCELED.value)
    give(dao, 1, eccp, "Approved")

    assert service.get_member_skills(8, 1)["skills"][0]["skillStatus"] == "Canceled"


def test_member_skills_not_a_direct_report_raises(service):
    with pytest.raises(NotDirectReportError):
        service.get_member_skills(8, 50)


def test_member_skills_unknown_person_raises(service):
    with pytest.raises(PersonNotFoundError):
        service.get_member_skills(8, 12345)


# ---------- RM-03 add a skill ----------

def test_add_skill_is_approved_with_proficiency_and_manager_as_reviewer(service, dao, java):
    entry = service.add_skill(8, 1, java.skill_id, proficiency=3)

    assert (entry["status"], entry["proficiencyName"], entry["reviewerName"]) == ("Approved", "Expert", "Brantley Whitney")
    row = dao.find_person_skill(1, java.skill_id)
    assert (row.requested_by, row.reviewed_by) == (8, 8)
    assert row.reviewed_date is not None


def test_add_skill_brings_back_a_canceled_row(service, dao, java):
    give(dao, 1, java, "Canceled")

    assert service.add_skill(8, 1, java.skill_id, proficiency=2)["status"] == "Approved"
    assert len(dao.list_person_skills(1)) == 1


def test_add_skill_already_approved_raises(service, dao, java):
    give(dao, 1, java, "Approved")
    with pytest.raises(AlreadyApprovedError):
        service.add_skill(8, 1, java.skill_id)


def test_add_skill_already_requested_raises(service, dao, java):
    give(dao, 1, java, "Requested")
    with pytest.raises(RequestPendingError):
        service.add_skill(8, 1, java.skill_id)


def test_add_skill_canceled_in_catalog_raises(service, dao):
    eccp = dao.add_skill("ECCP", SkillType.TECHNOLOGY.value, status=SkillStatus.CANCELED.value)
    with pytest.raises(SkillNotFoundError):
        service.add_skill(8, 1, eccp.skill_id)


@pytest.mark.parametrize("bad_level", [0, 4, 9])
def test_add_skill_with_undefined_proficiency_raises(service, java, bad_level):
    with pytest.raises(InvalidProficiencyError):
        service.add_skill(8, 1, java.skill_id, proficiency=bad_level)


def test_add_skill_not_a_direct_report_raises(service, java):
    with pytest.raises(NotDirectReportError):
        service.add_skill(8, 50, java.skill_id)


def test_assignable_skills_exclude_requested_approved_and_canceled_in_catalog(service, dao, java):
    scrum = dao.add_skill("Scrum Master", SkillType.KNOWLEDGE.value)
    dao.add_skill("QA Testing", SkillType.KNOWLEDGE.value)
    dao.add_skill("ECCP", SkillType.TECHNOLOGY.value, status=SkillStatus.CANCELED.value)
    give(dao, 1, java, "Approved")
    give(dao, 1, scrum, "Requested")

    assignable = service.list_assignable_skills(8, 1)

    assert [s["skillName"] for s in assignable] == ["QA Testing"]
    assert len(assignable[0]["levels"]) == 3


# ---------- RM-04, RM-05, RM-07, RM-08 ----------

@pytest.mark.parametrize("before,after", [
    ("Requested", "Approved"), ("Requested", "Canceled"), ("Approved", "Canceled"), ("Canceled", "Approved"),
])
def test_each_allowed_status_change_records_the_reviewer(service, dao, java, before, after):
    give(dao, 1, java, before)

    entry = service.change_status(8, 1, java.skill_id, after)

    assert entry["status"] == after
    assert entry["reviewerName"] == "Brantley Whitney"
    assert entry["reviewedDate"] is not None


def test_reject_saves_the_note(service, dao, java):
    give(dao, 1, java, "Requested")

    entry = service.change_status(8, 1, java.skill_id, "Canceled", note="  Please add project evidence ")

    assert entry["reviewNote"] == "Please add project evidence"


def test_reject_without_a_note_is_allowed(service, dao, java):
    give(dao, 1, java, "Requested")
    assert service.change_status(8, 1, java.skill_id, "Canceled", note="   ")["reviewNote"] is None


def test_disallowed_status_change_raises(service, dao, java):
    give(dao, 1, java, "Approved")
    with pytest.raises(InvalidStatusChangeError):
        service.change_status(8, 1, java.skill_id, "Approved")


def test_change_status_missing_row_raises(service, java):
    with pytest.raises(PersonSkillNotFoundError):
        service.change_status(8, 1, java.skill_id, "Approved")


def test_approve_after_skill_canceled_in_catalog_raises(service, dao, java):
    give(dao, 1, java, "Requested")
    java.status = SkillStatus.CANCELED.value

    with pytest.raises(SkillRetiredError):
        service.change_status(8, 1, java.skill_id, "Approved")
    assert dao.find_person_skill(1, java.skill_id).status == "Requested"


def test_bring_back_after_skill_canceled_in_catalog_raises(service, dao, java):
    give(dao, 1, java, "Canceled")
    java.status = SkillStatus.CANCELED.value
    with pytest.raises(SkillRetiredError):
        service.change_status(8, 1, java.skill_id, "Approved")


def test_reject_still_works_after_skill_canceled_in_catalog(service, dao, java):
    give(dao, 1, java, "Requested")
    java.status = SkillStatus.CANCELED.value
    assert service.change_status(8, 1, java.skill_id, "Canceled")["status"] == "Canceled"


def test_change_proficiency(service, dao, java):
    give(dao, 1, java, "Approved", proficiency=1)
    assert service.change_proficiency(8, 1, java.skill_id, 3)["proficiencyName"] == "Expert"


def test_change_proficiency_only_for_approved_skills(service, dao, java):
    give(dao, 1, java, "Canceled")
    with pytest.raises(InvalidStatusChangeError):
        service.change_proficiency(8, 1, java.skill_id, 2)


def test_change_proficiency_to_undefined_level_raises(service, dao, java):
    give(dao, 1, java, "Approved")
    with pytest.raises(InvalidProficiencyError):
        service.change_proficiency(8, 1, java.skill_id, 9)


def test_custom_levels_are_respected(service, dao, java):
    dao.set_levels(java.skill_id, [(1, "Beginner"), (2, "Intermediate"), (3, "Expert"), (4, "Principal")])
    give(dao, 1, java, "Approved")
    assert service.change_proficiency(8, 1, java.skill_id, 4)["proficiencyName"] == "Principal"


# ---------- RM-06 pending, RM-09 bulk ----------

def test_pending_only_has_requested_skills_from_direct_reports(service, dao, java):
    scrum = dao.add_skill("Scrum Master", SkillType.KNOWLEDGE.value)
    give(dao, 1, java, "Requested", proficiency=2, note="Certified")
    give(dao, 1, scrum, "Approved")
    give(dao, 50, java, "Requested")

    pending = service.list_pending(8)

    assert len(pending) == 1
    assert (pending[0]["personName"], pending[0]["skillName"]) == ("Kamryn Villa", "Java")
    assert (pending[0]["proficiencyName"], pending[0]["employeeNote"]) == ("Intermediate", "Certified")


def test_bulk_approve_reports_each_result(service, dao, java):
    scrum = dao.add_skill("Scrum Master", SkillType.KNOWLEDGE.value)
    give(dao, 1, java, "Requested")
    give(dao, 2, scrum, "Requested")
    give(dao, 50, java, "Requested")  # not on the team

    result = service.decide_many(8, [(1, java.skill_id), (2, scrum.skill_id), (50, java.skill_id)], "Approved")

    assert len(result["done"]) == 2
    assert [f["personId"] for f in result["failed"]] == [50]
    assert dao.find_person_skill(2, scrum.skill_id).status == "Approved"


# ---------- RM-10 find by skill ----------

def test_find_by_skill_lists_approved_holders_highest_proficiency_first(service, dao, java):
    give(dao, 1, java, "Approved", proficiency=1)
    give(dao, 2, java, "Approved", proficiency=3)

    result = service.find_by_skill(8, java.skill_id)

    assert [(p["personName"], p["proficiencyName"]) for p in result["people"]] == [
        ("Clay Li", "Expert"), ("Kamryn Villa", "Beginner"),
    ]


def test_find_by_skill_ignores_requested_and_canceled(service, dao, java):
    give(dao, 1, java, "Requested")
    give(dao, 2, java, "Canceled")
    assert service.find_by_skill(8, java.skill_id)["people"] == []


def test_find_by_unknown_skill_raises(service):
    with pytest.raises(SkillNotFoundError):
        service.find_by_skill(8, 12345)

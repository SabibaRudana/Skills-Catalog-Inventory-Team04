# Unit tests for OrgViewService, using the in-memory DAO so no database is
# needed.

import pytest

from app.catalog.service import SkillNotFoundError
from app.myskills.service import PersonNotFoundError
from app.orgview.dao import InMemoryOrgViewDAO
from app.orgview.service import OrgViewService


@pytest.fixture
def dao():
    return InMemoryOrgViewDAO()


@pytest.fixture
def service(dao):
    return OrgViewService(dao)


def test_unknown_person_raises_person_not_found(service):
    with pytest.raises(PersonNotFoundError):
        service.list_org_skills(999)


def test_skills_list_counts_only_approved_person_skills(dao, service):
    dao.add_organization(1, "IT Support Services")
    dao.add_person(1, "Monica Sullivan", organization_id=1)
    dao.add_person(2, "Eva McPherson", organization_id=1)
    dao.add_person(3, "Foster Avila", organization_id=1)
    skill = dao.add_skill("Java", "Technology")
    dao.add_person_skill(1, skill.skill_id, "Approved")
    dao.add_person_skill(2, skill.skill_id, "Requested")
    dao.add_person_skill(3, skill.skill_id, "Canceled")

    result = service.list_org_skills(1)

    assert result["skills"] == [
        {"skillId": skill.skill_id, "skillName": "Java", "skillType": "Technology", "peopleCount": 1}
    ]


def test_skills_list_ignores_canceled_catalog_skills(dao, service):
    dao.add_organization(1, "IT Support Services")
    dao.add_person(1, "Monica Sullivan", organization_id=1)
    dao.add_skill("Java", "Technology")
    canceled = dao.add_skill("Old Tool", "Technology", status="Canceled")
    dao.add_person_skill(1, canceled.skill_id, "Approved")

    result = service.list_org_skills(1)

    assert [s["skillName"] for s in result["skills"]] == ["Java"]


def test_skills_list_counts_only_people_in_the_leaders_organization(dao, service):
    dao.add_organization(1, "IT Support Services")
    dao.add_organization(2, "Finance")
    dao.add_person(1, "Monica Sullivan", organization_id=1)
    dao.add_person(2, "Someone Else", organization_id=2)
    skill = dao.add_skill("Java", "Technology")
    dao.add_person_skill(1, skill.skill_id, "Approved")
    dao.add_person_skill(2, skill.skill_id, "Approved")

    result = service.list_org_skills(1)

    assert result["peopleCount"] == 1
    assert result["skills"][0]["peopleCount"] == 1


def test_skills_sort_order_count_high_to_low_then_name(dao, service):
    dao.add_organization(1, "IT Support Services")
    dao.add_person(1, "Monica Sullivan", organization_id=1)
    dao.add_person(2, "Eva McPherson", organization_id=1)
    dao.add_person(3, "Foster Avila", organization_id=1)
    zebra = dao.add_skill("Zebra Skill", "Other")
    apple = dao.add_skill("Apple Skill", "Other")
    nobody = dao.add_skill("Nobody Has This", "Other")
    dao.add_person_skill(1, zebra.skill_id, "Approved")
    dao.add_person_skill(1, apple.skill_id, "Approved")
    dao.add_person_skill(2, apple.skill_id, "Approved")

    result = service.list_org_skills(1)

    assert [s["skillName"] for s in result["skills"]] == ["Apple Skill", "Zebra Skill", "Nobody Has This"]
    assert result["skills"][2]["peopleCount"] == 0


def test_people_list_for_a_skill_only_approved_same_org_sorted_by_name(dao, service):
    dao.add_organization(1, "IT Support Services")
    dao.add_organization(2, "Finance")
    dao.add_person(1, "Monica Sullivan", organization_id=1)
    dao.add_person(2, "Zane Howard", organization_id=1, manager_person_id=1)
    dao.add_person(3, "Amy Baker", organization_id=1, manager_person_id=1)
    dao.add_person(4, "Requested Only", organization_id=1)
    dao.add_person(5, "Other Org Person", organization_id=2)
    skill = dao.add_skill("Java", "Technology")
    dao.add_person_skill(2, skill.skill_id, "Approved")
    dao.add_person_skill(3, skill.skill_id, "Approved")
    dao.add_person_skill(4, skill.skill_id, "Requested")
    dao.add_person_skill(5, skill.skill_id, "Approved")

    result = service.list_people_with_skill(1, skill.skill_id)

    assert result["peopleCount"] == 2
    assert [p["personName"] for p in result["people"]] == ["Amy Baker", "Zane Howard"]


def test_person_with_no_manager_has_null_manager_name(dao, service):
    dao.add_organization(1, "IT Support Services")
    dao.add_person(1, "Monica Sullivan", organization_id=1)
    dao.add_person(2, "No Manager Person", organization_id=1, manager_person_id=None)
    skill = dao.add_skill("Java", "Technology")
    dao.add_person_skill(2, skill.skill_id, "Approved")

    result = service.list_people_with_skill(1, skill.skill_id)

    assert result["people"] == [
        {"personId": 2, "personName": "No Manager Person", "managerName": None}
    ]


def test_people_list_unknown_skill_raises_skill_not_found(dao, service):
    dao.add_organization(1, "IT Support Services")
    dao.add_person(1, "Monica Sullivan", organization_id=1)

    with pytest.raises(SkillNotFoundError):
        service.list_people_with_skill(1, 999)


def test_people_list_canceled_skill_raises_skill_not_found(dao, service):
    dao.add_organization(1, "IT Support Services")
    dao.add_person(1, "Monica Sullivan", organization_id=1)
    skill = dao.add_skill("Old Tool", "Technology", status="Canceled")

    with pytest.raises(SkillNotFoundError):
        service.list_people_with_skill(1, skill.skill_id)


def test_people_list_unknown_person_raises_person_not_found(service):
    with pytest.raises(PersonNotFoundError):
        service.list_people_with_skill(999, 1)


def test_people_list_empty_is_not_an_error(dao, service):
    dao.add_organization(1, "IT Support Services")
    dao.add_person(1, "Monica Sullivan", organization_id=1)
    skill = dao.add_skill("Java", "Technology")

    result = service.list_people_with_skill(1, skill.skill_id)

    assert result["peopleCount"] == 0
    assert result["people"] == []

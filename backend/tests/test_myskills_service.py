# Unit tests for MySkillsService, using the in-memory DAOs so no database
# is needed.

import pytest

from app.catalog.dao import InMemorySkillDAO
from app.catalog.models import PersonSkill, PersonSkillStatus, Skill, SkillStatus, SkillType
from app.catalog.service import SkillNotFoundError
from app.myskills.dao import InMemoryPersonSkillDAO
from app.myskills.service import (
    AlreadyOnProfileError,
    CannotCancelError,
    MySkillsService,
    PersonNotFoundError,
    PersonSkillNotFoundError,
)


@pytest.fixture
def skill_dao():
    return InMemorySkillDAO()


@pytest.fixture
def person_skill_dao():
    return InMemoryPersonSkillDAO()


@pytest.fixture
def service(skill_dao, person_skill_dao):
    return MySkillsService(skill_dao, person_skill_dao)


def add_skill(skill_dao, name, skill_type, status=SkillStatus.APPROVED.value):
    return skill_dao.save(Skill(skill_name=name, skill_type=skill_type, status=status))


def add_person_skill(person_skill_dao, person_id, skill_id, status):
    return person_skill_dao.save_person_skill(
        PersonSkill(person_id=person_id, skill_id=skill_id, status=status)
    )


def test_list_people_returns_every_person(service, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    person_skill_dao.add_person(2, "Jamie Lee")

    result = service.list_people()

    assert [p.person_name for p in result] == ["Alex Morgan", "Jamie Lee"]


def test_list_my_skills_returns_the_persons_rows(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    java = add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)
    add_person_skill(person_skill_dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)

    result = service.list_my_skills(1)

    assert len(result) == 1
    assert result[0]["skillName"] == "Java"
    assert result[0]["status"] == "Approved"


def test_list_my_skills_unknown_person_raises(service):
    with pytest.raises(PersonNotFoundError):
        service.list_my_skills(999)


def test_browse_hides_canceled_skills(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value, status=SkillStatus.APPROVED.value)
    add_skill(skill_dao, "ECCP", SkillType.TECHNOLOGY.value, status=SkillStatus.CANCELED.value)

    result = service.browse(1, search=None, skill_type=None)

    names = [entry["skillName"] for entry in result]
    assert "Java" in names
    assert "ECCP" not in names


def test_browse_search_ignores_capital_letters(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)
    add_skill(skill_dao, "Scrum Master", SkillType.KNOWLEDGE.value)

    result = service.browse(1, search="JAVA", skill_type=None)

    assert [entry["skillName"] for entry in result] == ["Java"]


def test_browse_filters_by_type(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)
    add_skill(skill_dao, "Scrum Master", SkillType.KNOWLEDGE.value)

    result = service.browse(1, search=None, skill_type=SkillType.KNOWLEDGE.value)

    assert [entry["skillName"] for entry in result] == ["Scrum Master"]


def test_browse_includes_my_status_when_present(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    java = add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)
    add_person_skill(person_skill_dao, 1, java.skill_id, PersonSkillStatus.REQUESTED.value)

    result = service.browse(1, search=None, skill_type=None)

    assert result[0]["myStatus"] == "Requested"


def test_request_a_new_skill_creates_a_requested_row(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    java = add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)

    row = service.request_skill(1, java.skill_id)

    assert row.status == "Requested"


def test_request_an_already_requested_skill_raises(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    java = add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)
    service.request_skill(1, java.skill_id)

    with pytest.raises(AlreadyOnProfileError):
        service.request_skill(1, java.skill_id)


def test_request_an_approved_skill_raises(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    java = add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)
    add_person_skill(person_skill_dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)

    with pytest.raises(AlreadyOnProfileError):
        service.request_skill(1, java.skill_id)


def test_request_a_canceled_request_resets_to_requested(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    java = add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)
    service.request_skill(1, java.skill_id)
    service.cancel_request(1, java.skill_id)

    row = service.request_skill(1, java.skill_id)

    assert row.status == "Requested"


def test_request_a_missing_skill_raises(service, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")

    with pytest.raises(SkillNotFoundError):
        service.request_skill(1, 999)


def test_request_a_canceled_catalog_skill_raises(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    eccp = add_skill(skill_dao, "ECCP", SkillType.TECHNOLOGY.value, status=SkillStatus.CANCELED.value)

    with pytest.raises(SkillNotFoundError):
        service.request_skill(1, eccp.skill_id)


def test_cancel_a_requested_skill_sets_canceled(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    java = add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)
    service.request_skill(1, java.skill_id)

    row = service.cancel_request(1, java.skill_id)

    assert row.status == "Canceled"


def test_cancel_an_approved_skill_raises(service, skill_dao, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")
    java = add_skill(skill_dao, "Java", SkillType.TECHNOLOGY.value)
    add_person_skill(person_skill_dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)

    with pytest.raises(CannotCancelError):
        service.cancel_request(1, java.skill_id)


def test_cancel_a_missing_row_raises(service, person_skill_dao):
    person_skill_dao.add_person(1, "Alex Morgan")

    with pytest.raises(PersonSkillNotFoundError):
        service.cancel_request(1, 999)

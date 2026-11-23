# Unit tests for CatalogService, using InMemorySkillDAO so no database is needed.

import pytest

from app.catalog.dao import InMemorySkillDAO
from app.catalog.models import PersonSkillStatus
from app.catalog.service import (
    CatalogService,
    DuplicateSkillNameError,
    InvalidSkillNameError,
    SkillNotFoundError,
)


@pytest.fixture
def dao():
    return InMemorySkillDAO()


@pytest.fixture
def service(dao):
    return CatalogService(dao)


def test_add_skill_saves_it_as_approved(service):
    skill = service.add_skill("Data Analysis", "Technology")

    assert skill.skill_id is not None
    assert skill.skill_name == "Data Analysis"
    assert skill.status == "Approved"
    assert skill.skill_type == "Technology"


def test_add_skill_rejects_duplicate_name(service):
    service.add_skill("Java", "Technology")

    with pytest.raises(DuplicateSkillNameError):
        service.add_skill("Java", "Technology")


def test_add_skill_rejects_duplicate_name_with_different_case_and_spacing(service):
    service.add_skill("Java", "Technology")

    with pytest.raises(DuplicateSkillNameError):
        service.add_skill("  JAVA  ", "Technology")


def test_add_skill_rejects_empty_name(service):
    with pytest.raises(InvalidSkillNameError):
        service.add_skill("   ", "Technology")


def test_update_skill_without_renaming_succeeds(service):
    skill = service.add_skill("Java", "Technology")

    updated = service.update_skill(skill.skill_id, "Java", "Technology", "Approved")

    assert updated.skill_name == "Java"


def test_update_skill_rejects_rename_to_another_skills_name(service):
    service.add_skill("Java", "Technology")
    skill_b = service.add_skill("C++", "Technology")

    with pytest.raises(DuplicateSkillNameError):
        service.update_skill(skill_b.skill_id, "Java", "Technology", "Approved")


def test_update_skill_not_found_raises(service):
    with pytest.raises(SkillNotFoundError):
        service.update_skill(999, "Java", "Technology", "Approved")


def test_get_skill_returns_the_matching_skill(service):
    skill = service.add_skill("Java", "Technology")

    found = service.get_skill(skill.skill_id)

    assert found.skill_id == skill.skill_id
    assert found.skill_name == "Java"


def test_get_skill_not_found_raises(service):
    with pytest.raises(SkillNotFoundError):
        service.get_skill(999)


def test_cancel_skill_sets_status_canceled(service):
    skill = service.add_skill("Java", "Technology")

    canceled = service.update_skill(skill.skill_id, "Java", "Technology", "Canceled")

    assert canceled.status == "Canceled"


def test_canceled_skill_can_be_set_back_to_approved(service):
    skill = service.add_skill("Java", "Technology")
    service.update_skill(skill.skill_id, "Java", "Technology", "Canceled")

    restored = service.update_skill(skill.skill_id, "Java", "Technology", "Approved")

    assert restored.status == "Approved"


def test_list_skills_by_type_groups_and_orders_types(service):
    service.add_skill("Java", "Technology")
    service.add_skill("Scrum Master", "Knowledge")
    service.add_skill("Project Management", "Experience")
    service.add_skill("Agentic AI", "Other")

    groups = service.list_skills_by_type()

    assert [group["skillType"] for group in groups] == [
        "Technology",
        "Experience",
        "Knowledge",
        "Other",
    ]


def test_list_skills_by_type_only_includes_types_with_skills(service):
    service.add_skill("Java", "Technology")

    groups = service.list_skills_by_type()

    assert len(groups) == 1
    assert groups[0]["skillType"] == "Technology"


def test_list_skills_by_type_includes_canceled_skills(service):
    skill = service.add_skill("ECCP", "Technology")
    service.update_skill(skill.skill_id, "ECCP", "Technology", "Canceled")

    groups = service.list_skills_by_type()

    assert groups[0]["skills"][0]["status"] == "Canceled"


def test_resource_count_counts_only_approved(service, dao):
    skill = service.add_skill("Java", "Technology")
    dao.add_person_skill(1, skill.skill_id, PersonSkillStatus.APPROVED.value)
    dao.add_person_skill(2, skill.skill_id, PersonSkillStatus.APPROVED.value)
    dao.add_person_skill(3, skill.skill_id, PersonSkillStatus.REQUESTED.value)
    dao.add_person_skill(4, skill.skill_id, PersonSkillStatus.CANCELED.value)

    assert service.count_resources(skill.skill_id) == 2


def test_list_skills_by_type_includes_resource_count(service, dao):
    skill = service.add_skill("Java", "Technology")
    dao.add_person_skill(1, skill.skill_id, PersonSkillStatus.APPROVED.value)

    groups = service.list_skills_by_type()

    assert groups[0]["skills"][0]["resourceCount"] == 1

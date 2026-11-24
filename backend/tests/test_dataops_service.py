# Unit tests for DataOpsService, using InMemoryDataOpsDAO so no database
# is needed.

import pytest

from app.catalog.models import PersonSkill, PersonSkillStatus, SkillStatus, SkillType
from app.dataops.dao import InMemoryDataOpsDAO
from app.dataops.service import DataOpsService, InvalidExportStatusError


@pytest.fixture
def dao():
    return InMemoryDataOpsDAO()


@pytest.fixture
def service(dao):
    return DataOpsService(dao)


def add_person_skill(dao, person_id, skill_id, status):
    return dao.save_person_skill(PersonSkill(person_id=person_id, skill_id=skill_id, status=status))


def test_export_catalog_columns_and_sorting(service, dao):
    dao.add_skill("Scrum Master", SkillType.KNOWLEDGE.value)
    dao.add_skill("Java", SkillType.TECHNOLOGY.value)

    csv_text = service.export_catalog(None)

    assert csv_text.splitlines() == [
        "Skill name,Skill type,Status",
        "Java,Technology,Approved",
        "Scrum Master,Knowledge,Approved",
    ]


def test_export_catalog_status_filter(service, dao):
    dao.add_skill("Java", SkillType.TECHNOLOGY.value, status=SkillStatus.APPROVED.value)
    dao.add_skill("ECCP", SkillType.TECHNOLOGY.value, status=SkillStatus.CANCELED.value)

    csv_text = service.export_catalog("Canceled")

    assert csv_text.splitlines() == ["Skill name,Skill type,Status", "ECCP,Technology,Canceled"]


def test_export_catalog_invalid_status_raises(service):
    with pytest.raises(InvalidExportStatusError):
        service.export_catalog("Deleted")


def test_export_catalog_empty_result_is_header_only(service, dao):
    dao.add_skill("Java", SkillType.TECHNOLOGY.value, status=SkillStatus.APPROVED.value)

    csv_text = service.export_catalog("Canceled")

    assert csv_text.splitlines() == ["Skill name,Skill type,Status"]


def test_export_catalog_formula_safety(service, dao):
    dao.add_skill("=cmd|'/c calc'!A1", SkillType.OTHER.value)

    csv_text = service.export_catalog(None)

    assert "'=cmd" in csv_text


def test_export_inventory_columns_and_sorting(service, dao):
    dao.add_person(2, "Clay Li")
    dao.add_person(1, "Kamryn Villa")
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    scrum = dao.add_skill("Scrum Master", SkillType.KNOWLEDGE.value)
    add_person_skill(dao, 1, scrum.skill_id, PersonSkillStatus.APPROVED.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)
    add_person_skill(dao, 2, java.skill_id, PersonSkillStatus.REQUESTED.value)

    csv_text = service.export_inventory(None)

    assert csv_text.splitlines() == [
        "Person name,Skill name,Status",
        "Clay Li,Java,Requested",
        "Kamryn Villa,Java,Approved",
        "Kamryn Villa,Scrum Master,Approved",
    ]


def test_export_inventory_status_filter(service, dao):
    dao.add_person(1, "Kamryn Villa")
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)

    csv_text = service.export_inventory("Requested")

    assert csv_text.splitlines() == ["Person name,Skill name,Status"]


def test_export_inventory_invalid_status_raises(service):
    with pytest.raises(InvalidExportStatusError):
        service.export_inventory("Deleted")

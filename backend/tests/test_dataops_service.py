# Unit tests for DataOpsService, using InMemoryDataOpsDAO so no database
# is needed.

import io

import openpyxl
import pytest

from app.catalog.models import PersonSkill, PersonSkillStatus, SkillStatus, SkillType
from app.dataops.dao import InMemoryDataOpsDAO
from app.dataops.service import (
    DataOpsService,
    InvalidExportStatusError,
    MissingColumnError,
    UnsupportedFileError,
)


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


def csv_bytes(*rows) -> bytes:
    return ("\n".join(",".join(cell for cell in row) for row in rows)).encode("utf-8")


def xlsx_bytes(*rows) -> bytes:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_import_skills_valid_rows_are_added(service):
    file_bytes = csv_bytes(
        ["Skill name", "Skill type"],
        ["Data Analysis", "Technology"],
        ["Negotiation", "Knowledge"],
    )

    result = service.import_skills("skills.csv", file_bytes)

    assert result == {"added": 2, "skipped": 0, "rejected": []}


def test_import_skills_bad_type_is_rejected(service):
    file_bytes = csv_bytes(["Skill name", "Skill type"], ["Data Wrangling", "Tools"])

    result = service.import_skills("skills.csv", file_bytes)

    assert result["added"] == 0
    assert result["rejected"] == [
        {
            "row": 2,
            "value": "Data Wrangling",
            "reason": 'Unknown skill type "Tools". Use Knowledge, Experience, Technology or Other.',
        }
    ]


def test_import_skills_empty_name_is_rejected(service):
    file_bytes = csv_bytes(["Skill name", "Skill type"], ["", "Technology"])

    result = service.import_skills("skills.csv", file_bytes)

    assert result["rejected"] == [{"row": 2, "value": "", "reason": "Skill name is missing."}]


def test_import_skills_duplicate_in_file_is_rejected(service):
    file_bytes = csv_bytes(
        ["Skill name", "Skill type"],
        ["Java", "Technology"],
        ["Java", "Technology"],
    )

    result = service.import_skills("skills.csv", file_bytes)

    assert result["added"] == 1
    assert result["rejected"] == [
        {"row": 3, "value": "Java", "reason": "Appears twice in this file. Only the first one is imported."}
    ]


def test_import_skills_already_in_catalog_is_skipped_and_unchanged(service, dao):
    dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    file_bytes = csv_bytes(["Skill name", "Skill type"], ["Java", "Knowledge"])

    result = service.import_skills("skills.csv", file_bytes)

    assert result == {"added": 0, "skipped": 1, "rejected": []}
    existing = dao.find_skill_by_name("Java")
    assert existing.skill_type == SkillType.TECHNOLOGY.value


def test_import_skills_missing_column_raises(service):
    file_bytes = csv_bytes(["Skill name"], ["Java"])

    with pytest.raises(MissingColumnError):
        service.import_skills("skills.csv", file_bytes)


def test_import_skills_unsupported_file_type_raises(service):
    with pytest.raises(UnsupportedFileError):
        service.import_skills("skills.txt", b"Skill name,Skill type\nJava,Technology")


def test_import_skills_xlsx_works_like_csv(service):
    file_bytes = xlsx_bytes(["Skill name", "Skill type"], ["Data Analysis", "Technology"])

    result = service.import_skills("skills.xlsx", file_bytes)

    assert result == {"added": 1, "skipped": 0, "rejected": []}


def test_import_skills_corrupt_xlsx_raises_unsupported_file(service):
    with pytest.raises(UnsupportedFileError):
        service.import_skills("skills.xlsx", b"this is not a real xlsx file")


def test_import_skills_empty_file_raises_missing_column(service):
    with pytest.raises(MissingColumnError):
        service.import_skills("skills.csv", b"")


def test_import_skills_blank_row_is_skipped(service):
    file_bytes = csv_bytes(
        ["Skill name", "Skill type"],
        ["", ""],
        ["Java", "Technology"],
    )

    result = service.import_skills("skills.csv", file_bytes)

    assert result == {"added": 1, "skipped": 0, "rejected": []}


def test_import_resource_skills_valid_row_is_added_as_approved(service, dao):
    dao.add_person(1, "Kamryn Villa")
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    file_bytes = csv_bytes(["Person name", "Skill name"], ["Kamryn Villa", "Java"])

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result == {"added": 1, "skipped": 0, "rejected": []}
    assert dao.find_person_skill(1, java.skill_id).status == "Approved"


def test_import_resource_skills_empty_person_name_is_rejected(service, dao):
    dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    file_bytes = csv_bytes(["Person name", "Skill name"], ["", "Java"])

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result["rejected"] == [{"row": 2, "value": ", Java", "reason": "Person name is missing."}]


def test_import_resource_skills_empty_skill_name_is_rejected(service, dao):
    dao.add_person(1, "Kamryn Villa")
    file_bytes = csv_bytes(["Person name", "Skill name"], ["Kamryn Villa", ""])

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result["rejected"] == [{"row": 2, "value": "Kamryn Villa, ", "reason": "Skill name is missing."}]


def test_import_resource_skills_unknown_person_is_rejected(service, dao):
    dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    file_bytes = csv_bytes(["Person name", "Skill name"], ["Nobody Here", "Java"])

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result["rejected"] == [{"row": 2, "value": "Nobody Here, Java", "reason": "Person not found."}]


def test_import_resource_skills_ambiguous_person_name_is_rejected(service, dao):
    dao.add_person(1, "Jordan Lee")
    dao.add_person(2, "Jordan Lee")
    dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    file_bytes = csv_bytes(["Person name", "Skill name"], ["Jordan Lee", "Java"])

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result["rejected"] == [
        {"row": 2, "value": "Jordan Lee, Java", "reason": "More than one person has this name."}
    ]


def test_import_resource_skills_unknown_skill_is_rejected(service, dao):
    dao.add_person(1, "Kamryn Villa")
    file_bytes = csv_bytes(["Person name", "Skill name"], ["Kamryn Villa", "Nonexistent Skill"])

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result["rejected"] == [
        {"row": 2, "value": "Kamryn Villa, Nonexistent Skill", "reason": "Skill not found or canceled."}
    ]


def test_import_resource_skills_canceled_skill_is_rejected(service, dao):
    dao.add_person(1, "Kamryn Villa")
    dao.add_skill("ECCP", SkillType.TECHNOLOGY.value, status=SkillStatus.CANCELED.value)
    file_bytes = csv_bytes(["Person name", "Skill name"], ["Kamryn Villa", "ECCP"])

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result["rejected"] == [
        {"row": 2, "value": "Kamryn Villa, ECCP", "reason": "Skill not found or canceled."}
    ]


def test_import_resource_skills_duplicate_pair_in_file_is_rejected(service, dao):
    dao.add_person(1, "Kamryn Villa")
    dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    file_bytes = csv_bytes(
        ["Person name", "Skill name"],
        ["Kamryn Villa", "Java"],
        ["Kamryn Villa", "Java"],
    )

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result["added"] == 1
    assert result["rejected"] == [
        {"row": 3, "value": "Kamryn Villa, Java", "reason": "Appears twice in this file. Only the first one is imported."}
    ]


def test_import_resource_skills_already_approved_is_skipped(service, dao):
    dao.add_person(1, "Kamryn Villa")
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, PersonSkillStatus.APPROVED.value)
    file_bytes = csv_bytes(["Person name", "Skill name"], ["Kamryn Villa", "Java"])

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result == {"added": 0, "skipped": 1, "rejected": []}


@pytest.mark.parametrize("starting_status", [PersonSkillStatus.REQUESTED.value, PersonSkillStatus.CANCELED.value])
def test_import_resource_skills_requested_or_canceled_row_set_to_approved(service, dao, starting_status):
    dao.add_person(1, "Kamryn Villa")
    java = dao.add_skill("Java", SkillType.TECHNOLOGY.value)
    add_person_skill(dao, 1, java.skill_id, starting_status)
    file_bytes = csv_bytes(["Person name", "Skill name"], ["Kamryn Villa", "Java"])

    result = service.import_resource_skills("resource-skills.csv", file_bytes)

    assert result == {"added": 1, "skipped": 0, "rejected": []}
    assert dao.find_person_skill(1, java.skill_id).status == "Approved"

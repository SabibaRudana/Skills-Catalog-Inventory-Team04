# service.py — all business rules for the Business Operations import and
# export page, plus the file reading. The controller calls these methods
# and never touches the DAO or a file directly.

import csv
import io
from pathlib import Path

import openpyxl

from app.catalog.models import PersonSkill, PersonSkillStatus, Skill, SkillStatus, SkillType
from app.dataops.dao import DataOpsDAO

# "All" means no filter; the other three match person_skill or skill status.
EXPORT_STATUSES = {"All", "Requested", "Approved", "Canceled"}

VALID_SKILL_TYPES = {t.value for t in SkillType}

SKILLS_IMPORT_COLUMNS = ["Skill name", "Skill type"]
RESOURCE_SKILLS_IMPORT_COLUMNS = ["Person name", "Skill name"]


class InvalidExportStatusError(Exception):
    """Raised when the status filter on an export is not one of the allowed values."""

    def __init__(self, status: str):
        self.status = status
        super().__init__(f"'{status}' is not a valid status filter.")


class UnsupportedFileError(Exception):
    """Raised when the uploaded file is not a .csv or .xlsx file, or
    cannot be read as one."""

    def __init__(self, file_name: str):
        self.file_name = file_name
        super().__init__(f"'{file_name}' is not a CSV or Excel file.")


class MissingColumnError(Exception):
    """Raised when a required column heading is missing from the file."""

    def __init__(self, column: str):
        self.column = column
        super().__init__(f"The column '{column}' is missing.")


def _normalize_heading(heading) -> str:
    """Lowercases and collapses extra spaces, so headings match ignoring
    capital letters and spacing."""
    return " ".join(str(heading).strip().lower().split())


def _csv_safe(value) -> str:
    """Puts a leading single quote in front of a cell that could run as a
    formula in Excel ('=', '+', '-' or '@')."""
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def _rows_to_csv(header: list[str], rows: list[list]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    for row in rows:
        writer.writerow([_csv_safe(value) for value in row])
    return buffer.getvalue()


class DataOpsService:
    def __init__(self, dao: DataOpsDAO):
        self._dao = dao

    def export_catalog(self, status: str | None) -> str:
        """The skills catalog as CSV text: Skill name, Skill type, Status.
        Sorted by skill name. Raises InvalidExportStatusError for a status
        that isn't All, Requested, Approved or Canceled."""
        self._validate_status(status)

        skills = self._dao.list_all_skills()
        if status and status != "All":
            skills = [s for s in skills if s.status == status]
        skills.sort(key=lambda s: s.skill_name.lower())

        rows = [[s.skill_name, s.skill_type, s.status] for s in skills]
        return _rows_to_csv(["Skill name", "Skill type", "Status"], rows)

    def export_inventory(self, status: str | None) -> str:
        """The skills inventory as CSV text: Person name, Skill name,
        Status. Sorted by person name, then skill name."""
        self._validate_status(status)

        person_skills = self._dao.list_all_person_skills()
        if status and status != "All":
            person_skills = [ps for ps in person_skills if ps.status == status]

        people_by_id = {p.person_id: p.person_name for p in self._dao.list_all_people()}
        skills_by_id = {s.skill_id: s.skill_name for s in self._dao.list_all_skills()}

        rows = [
            [people_by_id.get(ps.person_id, ""), skills_by_id.get(ps.skill_id, ""), ps.status]
            for ps in person_skills
        ]
        rows.sort(key=lambda r: (r[0].lower(), r[1].lower()))

        return _rows_to_csv(["Person name", "Skill name", "Status"], rows)

    def _validate_status(self, status: str | None) -> None:
        if status is not None and status not in EXPORT_STATUSES:
            raise InvalidExportStatusError(status)

    def import_skills(self, file_name: str, file_bytes: bytes) -> dict:
        """Adds each new skill from the file as Approved. A name already in
        the catalog is skipped and left unchanged. Raises UnsupportedFileError
        or MissingColumnError for a problem with the whole file."""
        headings, rows = self._read_rows(file_name, file_bytes)
        self._check_columns(headings, SKILLS_IMPORT_COLUMNS)

        added = 0
        skipped = 0
        rejected = []
        seen_names = set()

        for row_number, row in rows:
            name = row.get("skill name", "")
            skill_type = row.get("skill type", "")

            if not name:
                rejected.append({"row": row_number, "value": name, "reason": "Skill name is missing."})
                continue

            if skill_type not in VALID_SKILL_TYPES:
                rejected.append({
                    "row": row_number,
                    "value": name,
                    "reason": f'Unknown skill type "{skill_type}". Use Knowledge, Experience, Technology or Other.',
                })
                continue

            key = name.lower()
            if key in seen_names:
                rejected.append({
                    "row": row_number,
                    "value": name,
                    "reason": "Appears twice in this file. Only the first one is imported.",
                })
                continue
            seen_names.add(key)

            if self._dao.find_skill_by_name(name) is not None:
                skipped += 1
                continue

            self._dao.save_skill(Skill(skill_name=name, skill_type=skill_type, status=SkillStatus.APPROVED.value))
            added += 1

        return {"added": added, "skipped": skipped, "rejected": rejected}

    def import_resource_skills(self, file_name: str, file_bytes: bytes) -> dict:
        """Gives each person in the file their skill, Approved right away
        (this skips the Requested step on purpose, since it is a bulk
        import by an admin). Raises UnsupportedFileError or
        MissingColumnError for a problem with the whole file."""
        headings, rows = self._read_rows(file_name, file_bytes)
        self._check_columns(headings, RESOURCE_SKILLS_IMPORT_COLUMNS)

        added = 0
        skipped = 0
        rejected = []
        seen_pairs = set()

        for row_number, row in rows:
            person_name = row.get("person name", "")
            skill_name = row.get("skill name", "")
            value = f"{person_name}, {skill_name}"

            if not person_name:
                rejected.append({"row": row_number, "value": value, "reason": "Person name is missing."})
                continue

            if not skill_name:
                rejected.append({"row": row_number, "value": value, "reason": "Skill name is missing."})
                continue

            matches = self._dao.find_people_by_name(person_name)
            if len(matches) == 0:
                rejected.append({"row": row_number, "value": value, "reason": "Person not found."})
                continue
            if len(matches) > 1:
                rejected.append({"row": row_number, "value": value, "reason": "More than one person has this name."})
                continue
            person = matches[0]

            skill = self._dao.find_skill_by_name(skill_name)
            if skill is None or skill.status == SkillStatus.CANCELED.value:
                rejected.append({"row": row_number, "value": value, "reason": "Skill not found or canceled."})
                continue

            pair = (person.person_id, skill.skill_id)
            if pair in seen_pairs:
                rejected.append({
                    "row": row_number,
                    "value": value,
                    "reason": "Appears twice in this file. Only the first one is imported.",
                })
                continue
            seen_pairs.add(pair)

            existing = self._dao.find_person_skill(person.person_id, skill.skill_id)
            if existing is None:
                self._dao.save_person_skill(
                    PersonSkill(
                        person_id=person.person_id, skill_id=skill.skill_id,
                        status=PersonSkillStatus.APPROVED.value,
                    )
                )
                added += 1
            elif existing.status == PersonSkillStatus.APPROVED.value:
                skipped += 1
            else:
                existing.status = PersonSkillStatus.APPROVED.value
                self._dao.update_person_skill(existing)
                added += 1

        return {"added": added, "skipped": skipped, "rejected": rejected}

    def _read_rows(self, file_name: str, file_bytes: bytes) -> tuple[list[str], list[tuple[int, dict]]]:
        """Reads a .csv or .xlsx file into (normalized headings, rows).
        Each row is (spreadsheet row number, {normalized heading: value}).
        The heading row is row 1, so the first data row is row 2.
        Completely blank rows are skipped. Raises UnsupportedFileError if
        the file is not a .csv or .xlsx, or cannot be read as one."""
        extension = Path(file_name).suffix.lower()

        try:
            if extension == ".csv":
                grid = list(csv.reader(io.StringIO(file_bytes.decode("utf-8-sig"))))
            elif extension == ".xlsx":
                workbook = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
                grid = [list(row) for row in workbook.worksheets[0].iter_rows(values_only=True)]
            else:
                raise UnsupportedFileError(file_name)
        except UnsupportedFileError:
            raise
        except Exception as exc:
            raise UnsupportedFileError(file_name) from exc

        if not grid:
            return [], []

        headings = [_normalize_heading(h) for h in grid[0]]
        rows = []
        for row_number, raw_row in enumerate(grid[1:], start=2):
            values = [("" if v is None else str(v)).strip() for v in raw_row]
            if not any(values):
                continue
            rows.append((row_number, dict(zip(headings, values))))

        return headings, rows

    def _check_columns(self, headings: list[str], required: list[str]) -> None:
        for column in required:
            if _normalize_heading(column) not in headings:
                raise MissingColumnError(column)

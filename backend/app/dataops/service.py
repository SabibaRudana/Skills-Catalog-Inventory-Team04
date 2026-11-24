# service.py — all business rules for the Business Operations import and
# export page, plus the file reading. The controller calls these methods
# and never touches the DAO or a file directly.

import csv
import io

from app.dataops.dao import DataOpsDAO

# "All" means no filter; the other three match person_skill or skill status.
EXPORT_STATUSES = {"All", "Requested", "Approved", "Canceled"}


class InvalidExportStatusError(Exception):
    """Raised when the status filter on an export is not one of the allowed values."""

    def __init__(self, status: str):
        self.status = status
        super().__init__(f"'{status}' is not a valid status filter.")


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

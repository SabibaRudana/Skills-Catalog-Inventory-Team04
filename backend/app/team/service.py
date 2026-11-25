# service.py — all business rules for the Resource Manager pages (RM-01 to
# RM-10). The controller calls these methods and never touches the DAO.

from datetime import datetime, timezone
from typing import Optional

from app.catalog.models import PersonSkill, PersonSkillStatus, SkillStatus
from app.catalog.service import SkillNotFoundError
from app.myskills.service import PersonNotFoundError, PersonSkillNotFoundError
from app.team.dao import TeamDAO

APPROVED = PersonSkillStatus.APPROVED.value
REQUESTED = PersonSkillStatus.REQUESTED.value
CANCELED = PersonSkillStatus.CANCELED.value

# The only status changes a manager can make, as (from, to) pairs:
# approve, reject, remove, bring back.
ALLOWED_STATUS_CHANGES = {
    (REQUESTED, APPROVED),
    (REQUESTED, CANCELED),
    (APPROVED, CANCELED),
    (CANCELED, APPROVED),
}


class NotDirectReportError(Exception):
    """Raised when a manager acts on someone who is not their direct report."""

    def __init__(self, manager_id: int, person_id: int):
        self.manager_id = manager_id
        self.person_id = person_id
        super().__init__(f"Person {person_id} is not a direct report of manager {manager_id}.")


class AlreadyApprovedError(Exception):
    """Raised when adding a skill the person already has Approved."""

    def __init__(self, skill_id: int):
        self.skill_id = skill_id
        super().__init__(f"Skill {skill_id} is already approved for this person.")


class RequestPendingError(Exception):
    """Raised when adding a skill the person already requested."""

    def __init__(self, skill_id: int):
        self.skill_id = skill_id
        super().__init__(f"There is already a pending request for skill {skill_id}.")


class InvalidStatusChangeError(Exception):
    """Raised when a status change is not allowed from the current status."""

    def __init__(self, skill_id: int):
        self.skill_id = skill_id
        super().__init__(f"That change is not allowed for skill {skill_id}.")


class SkillRetiredError(Exception):
    """Raised when approving or bringing back a skill canceled in the catalog."""

    def __init__(self, skill_id: int):
        self.skill_id = skill_id
        super().__init__(f"Skill {skill_id} is canceled in the catalog.")


class InvalidProficiencyError(Exception):
    """Raised when a proficiency is not one of the skill's levels."""

    def __init__(self, skill_id: int, proficiency: int):
        self.skill_id = skill_id
        self.proficiency = proficiency
        super().__init__(f"{proficiency} is not a proficiency level for skill {skill_id}.")


class TeamService:
    def __init__(self, dao: TeamDAO):
        self._dao = dao

    # ---------- RM-01 My Team ----------

    def list_team(self, manager_id: int, search: Optional[str] = None) -> list[dict]:
        """Direct reports with approved and pending counts, by name. If search
        is given, only people with a matching Approved skill are included."""
        self._require_person(manager_id)
        entries = []
        for person in self._dao.list_direct_reports(manager_id):
            rows = self._dao.list_person_skills(person.person_id)
            approved = [r for r in rows if r.status == APPROVED]
            if search and not self._has_matching_skill(approved, search):
                continue
            entries.append({
                "personId": person.person_id,
                "personName": person.person_name,
                "department": self._dao.organization_name(person.organization_id),
                "approvedCount": len(approved),
                "pendingCount": sum(1 for r in rows if r.status == REQUESTED),
            })
        entries.sort(key=lambda e: e["personName"].lower())
        return entries

    # ---------- RM-02 profile ----------

    def get_member_skills(self, manager_id: int, person_id: int) -> dict:
        """One direct report's skills, whatever their status."""
        member = self._require_direct_report(manager_id, person_id)
        rows = self._dao.list_person_skills(person_id)
        skills = [self._to_entry(r) for r in rows]
        skills.sort(key=lambda e: e["skillName"].lower())
        return {
            "personId": member.person_id,
            "personName": member.person_name,
            "department": self._dao.organization_name(member.organization_id),
            "skills": skills,
        }

    # ---------- RM-03 add a skill ----------

    def list_assignable_skills(self, manager_id: int, person_id: int) -> list[dict]:
        """Approved catalog skills the person does not have Requested or
        Approved, each with its proficiency levels."""
        self._require_direct_report(manager_id, person_id)
        taken = {r.skill_id for r in self._dao.list_person_skills(person_id) if r.status in (REQUESTED, APPROVED)}
        skills = [s for s in self._dao.list_approved_skills() if s.skill_id not in taken]
        skills.sort(key=lambda s: (s.skill_type, s.skill_name.lower()))
        return [
            {
                "skillId": s.skill_id,
                "skillName": s.skill_name,
                "skillType": s.skill_type,
                "levels": self._levels(s.skill_id),
            }
            for s in skills
        ]

    def add_skill(self, manager_id: int, person_id: int, skill_id: int, proficiency: int = 1) -> dict:
        """Adds a skill, Approved right away, with the manager as requester and
        reviewer. A Canceled row is brought back instead of duplicated."""
        self._require_direct_report(manager_id, person_id)
        skill = self._dao.find_skill(skill_id)
        if skill is None or skill.status != SkillStatus.APPROVED.value:
            raise SkillNotFoundError(skill_id)
        self._check_proficiency(skill_id, proficiency)

        row = self._dao.find_person_skill(person_id, skill_id)
        if row is not None and row.status == APPROVED:
            raise AlreadyApprovedError(skill_id)
        if row is not None and row.status == REQUESTED:
            raise RequestPendingError(skill_id)

        if row is None:
            row = PersonSkill(person_id=person_id, skill_id=skill_id, status=APPROVED,
                              proficiency=proficiency, requested_by=manager_id)
            self._mark_reviewed(row, manager_id, None)
            return self._to_entry(self._dao.save_person_skill(row))

        row.status = APPROVED
        row.proficiency = proficiency
        row.requested_by = manager_id
        self._mark_reviewed(row, manager_id, None)
        return self._to_entry(self._dao.update_person_skill(row))

    # ---------- RM-04, RM-05, RM-07, RM-08 status changes ----------

    def change_status(self, manager_id: int, person_id: int, skill_id: int, status: str,
                      note: Optional[str] = None) -> dict:
        """The one status change for approve, reject, remove and bring back.
        Records who decided, when, and the optional note."""
        self._require_direct_report(manager_id, person_id)
        row = self._dao.find_person_skill(person_id, skill_id)
        if row is None:
            raise PersonSkillNotFoundError(person_id, skill_id)
        if (row.status, status) not in ALLOWED_STATUS_CHANGES:
            raise InvalidStatusChangeError(skill_id)
        if status == APPROVED:
            skill = self._dao.find_skill(skill_id)
            if skill is None or skill.status != SkillStatus.APPROVED.value:
                raise SkillRetiredError(skill_id)

        row.status = status
        self._mark_reviewed(row, manager_id, self._clean_note(note) if status == CANCELED else None)
        return self._to_entry(self._dao.update_person_skill(row))

    def change_proficiency(self, manager_id: int, person_id: int, skill_id: int, proficiency: int) -> dict:
        """RM-05: changes the proficiency of an Approved skill."""
        self._require_direct_report(manager_id, person_id)
        row = self._dao.find_person_skill(person_id, skill_id)
        if row is None:
            raise PersonSkillNotFoundError(person_id, skill_id)
        if row.status != APPROVED:
            raise InvalidStatusChangeError(skill_id)
        self._check_proficiency(skill_id, proficiency)

        row.proficiency = proficiency
        self._mark_reviewed(row, manager_id, row.review_note)
        return self._to_entry(self._dao.update_person_skill(row))

    # ---------- RM-06 pending requests, RM-09 bulk ----------

    def list_pending(self, manager_id: int) -> list[dict]:
        """Every Requested skill across the manager's direct reports, oldest first."""
        self._require_person(manager_id)
        entries = []
        for person in self._dao.list_direct_reports(manager_id):
            for row in self._dao.list_person_skills(person.person_id):
                if row.status == REQUESTED:
                    entry = self._to_entry(row)
                    entry["personId"] = person.person_id
                    entry["personName"] = person.person_name
                    entries.append(entry)
        entries.sort(key=lambda e: (e["requestedDate"] or "", e["personName"].lower()))
        return entries

    def decide_many(self, manager_id: int, requests: list[tuple[int, int]], status: str,
                    note: Optional[str] = None) -> dict:
        """RM-09: approves or rejects several requests. Each one succeeds or
        fails on its own; failures are reported, not raised."""
        done, failed = [], []
        for person_id, skill_id in requests:
            try:
                self.change_status(manager_id, person_id, skill_id, status, note)
                done.append({"personId": person_id, "skillId": skill_id})
            except (NotDirectReportError, PersonSkillNotFoundError, InvalidStatusChangeError,
                    SkillRetiredError, PersonNotFoundError) as error:
                failed.append({"personId": person_id, "skillId": skill_id, "reason": str(error)})
        return {"done": done, "failed": failed}

    # ---------- RM-10 find by skill ----------

    def find_by_skill(self, manager_id: int, skill_id: int) -> dict:
        """Direct reports with the skill Approved, highest proficiency first."""
        self._require_person(manager_id)
        skill = self._dao.find_skill(skill_id)
        if skill is None:
            raise SkillNotFoundError(skill_id)
        names = dict(self._dao.list_levels(skill_id))
        people = []
        for person in self._dao.list_direct_reports(manager_id):
            row = self._dao.find_person_skill(person.person_id, skill_id)
            if row is not None and row.status == APPROVED:
                people.append({
                    "personId": person.person_id,
                    "personName": person.person_name,
                    "proficiency": row.proficiency,
                    "proficiencyName": names.get(row.proficiency),
                })
        people.sort(key=lambda p: (-(p["proficiency"] or 0), p["personName"].lower()))
        return {"skillId": skill.skill_id, "skillName": skill.skill_name, "people": people}

    # ---------- helpers ----------

    def _require_person(self, person_id: int):
        person = self._dao.find_person(person_id)
        if person is None:
            raise PersonNotFoundError(person_id)
        return person

    def _require_direct_report(self, manager_id: int, person_id: int):
        self._require_person(manager_id)
        person = self._require_person(person_id)
        if person.manager_person_id != manager_id:
            raise NotDirectReportError(manager_id, person_id)
        return person

    def _levels(self, skill_id: int) -> list[dict]:
        return [{"rank": rank, "name": name} for rank, name in self._dao.list_levels(skill_id)]

    def _check_proficiency(self, skill_id: int, proficiency: int) -> None:
        if proficiency not in {rank for rank, _ in self._dao.list_levels(skill_id)}:
            raise InvalidProficiencyError(skill_id, proficiency)

    @staticmethod
    def _mark_reviewed(row: PersonSkill, manager_id: int, note: Optional[str]) -> None:
        row.reviewed_by = manager_id
        row.reviewed_date = datetime.now(timezone.utc)
        row.review_note = note

    @staticmethod
    def _clean_note(note: Optional[str]) -> Optional[str]:
        if note is None:
            return None
        note = note.strip()
        return note or None

    def _has_matching_skill(self, rows: list[PersonSkill], search: str) -> bool:
        clean = search.strip().lower()
        for row in rows:
            skill = self._dao.find_skill(row.skill_id)
            if skill and clean in skill.skill_name.lower():
                return True
        return False

    def _to_entry(self, row: PersonSkill) -> dict:
        skill = self._dao.find_skill(row.skill_id)
        levels = self._dao.list_levels(row.skill_id)
        reviewer = self._dao.find_person(row.reviewed_by) if row.reviewed_by else None
        return {
            "skillId": skill.skill_id,
            "skillName": skill.skill_name,
            "skillType": skill.skill_type,
            "skillStatus": skill.status,
            "status": row.status,
            "proficiency": row.proficiency,
            "proficiencyName": dict(levels).get(row.proficiency),
            "levels": [{"rank": rank, "name": name} for rank, name in levels],
            "requestedDate": row.requested_date.isoformat() if row.requested_date else None,
            "employeeNote": row.employee_note,
            "reviewedDate": row.reviewed_date.isoformat() if row.reviewed_date else None,
            "reviewerName": reviewer.person_name if reviewer else None,
            "reviewNote": row.review_note,
        }

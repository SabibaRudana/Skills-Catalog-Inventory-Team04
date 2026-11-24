# service.py — all business rules for the Resource Manager's team pages.
# The controller calls these methods and never touches the DAO directly.

from app.catalog.models import PersonSkill, PersonSkillStatus, SkillStatus
from app.catalog.service import SkillNotFoundError
from app.myskills.service import PersonNotFoundError, PersonSkillNotFoundError
from app.team.dao import TeamDAO

# The only status changes a manager is allowed to make, as (from, to) pairs.
ALLOWED_STATUS_CHANGES = {
    (PersonSkillStatus.REQUESTED.value, PersonSkillStatus.APPROVED.value),
    (PersonSkillStatus.REQUESTED.value, PersonSkillStatus.CANCELED.value),
    (PersonSkillStatus.APPROVED.value, PersonSkillStatus.CANCELED.value),
    (PersonSkillStatus.CANCELED.value, PersonSkillStatus.APPROVED.value),
}


class NotDirectReportError(Exception):
    """Raised when a manager tries to act on someone who is not their direct report."""

    def __init__(self, manager_id: int, person_id: int):
        self.manager_id = manager_id
        self.person_id = person_id
        super().__init__(f"Person {person_id} is not a direct report of manager {manager_id}.")


class AlreadyApprovedError(Exception):
    """Raised when adding a skill the person already has Approved."""

    def __init__(self, skill_id: int):
        self.skill_id = skill_id
        super().__init__(f"Skill {skill_id} is already approved for this person.")


class InvalidStatusChangeError(Exception):
    """Raised when a status change is not one of the allowed transitions."""

    def __init__(self, skill_id: int):
        self.skill_id = skill_id
        super().__init__(f"That status change is not allowed for skill {skill_id}.")


class TeamService:
    def __init__(self, dao: TeamDAO):
        self._dao = dao

    def list_team(self, manager_id: int, search: str | None) -> list[dict]:
        """A manager's direct reports, each with their approved and pending
        skill counts. If search is given, only people with an Approved
        skill matching it (case insensitive) are included."""
        self._require_manager(manager_id)
        reports = self._dao.list_direct_reports(manager_id)

        entries = []
        for person in reports:
            skills = self._dao.list_person_skills(person.person_id)
            approved = [s for s in skills if s.status == PersonSkillStatus.APPROVED.value]
            pending = [s for s in skills if s.status == PersonSkillStatus.REQUESTED.value]

            if search and not self._has_matching_approved_skill(approved, search):
                continue

            entries.append({
                "personId": person.person_id,
                "personName": person.person_name,
                "approvedCount": len(approved),
                "pendingCount": len(pending),
            })

        entries.sort(key=lambda e: e["personName"].lower())
        return entries

    def get_member_skills(self, manager_id: int, person_id: int) -> dict:
        """One direct report's skills, whatever their status."""
        member = self._require_direct_report(manager_id, person_id)
        skills = self._dao.list_person_skills(person_id)
        return {
            "personName": member.person_name,
            "skills": [self._to_skill_entry(ps) for ps in skills],
        }

    def list_assignable_skills(self, manager_id: int, person_id: int) -> list[dict]:
        """Approved catalog skills the person does not already have
        Requested or Approved (a Canceled row, or no row, both count)."""
        self._require_direct_report(manager_id, person_id)
        existing = self._dao.list_person_skills(person_id)
        unavailable_ids = {
            ps.skill_id
            for ps in existing
            if ps.status in (PersonSkillStatus.REQUESTED.value, PersonSkillStatus.APPROVED.value)
        }

        return [
            {"skillId": s.skill_id, "skillName": s.skill_name, "skillType": s.skill_type}
            for s in self._dao.list_approved_skills()
            if s.skill_id not in unavailable_ids
        ]

    def add_skill(self, manager_id: int, person_id: int, skill_id: int) -> PersonSkill:
        """Adds a skill to the person, Approved right away. Raises
        SkillNotFoundError if the skill does not exist or is not Approved,
        and AlreadyApprovedError if the person already has it Approved."""
        self._require_direct_report(manager_id, person_id)

        skill = self._dao.find_skill(skill_id)
        if skill is None or skill.status != SkillStatus.APPROVED.value:
            raise SkillNotFoundError(skill_id)

        existing = self._dao.find_person_skill(person_id, skill_id)
        if existing is None:
            new_row = PersonSkill(
                person_id=person_id, skill_id=skill_id, status=PersonSkillStatus.APPROVED.value
            )
            return self._dao.save_person_skill(new_row)

        if existing.status == PersonSkillStatus.APPROVED.value:
            raise AlreadyApprovedError(skill_id)

        existing.status = PersonSkillStatus.APPROVED.value
        return self._dao.update_person_skill(existing)

    def change_status(self, manager_id: int, person_id: int, skill_id: int, status: str) -> PersonSkill:
        """The one status change for approve, reject, remove and bring
        back. Raises PersonSkillNotFoundError if there is no row, and
        InvalidStatusChangeError if the transition is not allowed."""
        self._require_direct_report(manager_id, person_id)

        existing = self._dao.find_person_skill(person_id, skill_id)
        if existing is None:
            raise PersonSkillNotFoundError(person_id, skill_id)

        if (existing.status, status) not in ALLOWED_STATUS_CHANGES:
            raise InvalidStatusChangeError(skill_id)

        existing.status = status
        return self._dao.update_person_skill(existing)

    def list_pending(self, manager_id: int) -> list[dict]:
        """Every Requested skill across the manager's direct reports,
        sorted by person name then skill name."""
        self._require_manager(manager_id)
        reports = self._dao.list_direct_reports(manager_id)

        entries = []
        for person in reports:
            for ps in self._dao.list_person_skills(person.person_id):
                if ps.status != PersonSkillStatus.REQUESTED.value:
                    continue
                skill = self._dao.find_skill(ps.skill_id)
                entries.append({
                    "personId": person.person_id,
                    "personName": person.person_name,
                    "skillId": skill.skill_id,
                    "skillName": skill.skill_name,
                    "skillType": skill.skill_type,
                })

        entries.sort(key=lambda e: (e["personName"].lower(), e["skillName"].lower()))
        return entries

    def _require_manager(self, manager_id: int):
        manager = self._dao.find_person(manager_id)
        if manager is None:
            raise PersonNotFoundError(manager_id)
        return manager

    def _require_direct_report(self, manager_id: int, person_id: int):
        self._require_manager(manager_id)

        person = self._dao.find_person(person_id)
        if person is None:
            raise PersonNotFoundError(person_id)
        if person.manager_person_id != manager_id:
            raise NotDirectReportError(manager_id, person_id)
        return person

    def _has_matching_approved_skill(self, approved_person_skills: list[PersonSkill], search: str) -> bool:
        clean_search = search.strip().lower()
        for ps in approved_person_skills:
            skill = self._dao.find_skill(ps.skill_id)
            if skill and clean_search in skill.skill_name.lower():
                return True
        return False

    def _to_skill_entry(self, person_skill: PersonSkill) -> dict:
        skill = self._dao.find_skill(person_skill.skill_id)
        return {
            "skillId": skill.skill_id,
            "skillName": skill.skill_name,
            "skillType": skill.skill_type,
            "status": person_skill.status,
        }

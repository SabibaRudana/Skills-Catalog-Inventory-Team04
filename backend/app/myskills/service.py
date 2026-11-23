# service.py — all business rules for My Skills and Browse Skills. The
# controller calls these methods and never touches a DAO directly.

from app.catalog.dao import SkillDAO
from app.catalog.models import PersonSkill, PersonSkillStatus, SkillStatus
from app.catalog.service import SkillNotFoundError
from app.myskills.dao import PersonSkillDAO
from app.myskills.models import Person


class PersonNotFoundError(Exception):
    """Raised when a personId does not exist."""

    def __init__(self, person_id: int):
        self.person_id = person_id
        super().__init__(f"No person with id {person_id}.")


class PersonSkillNotFoundError(Exception):
    """Raised when cancelling a skill the person has no request for."""

    def __init__(self, person_id: int, skill_id: int):
        self.person_id = person_id
        self.skill_id = skill_id
        super().__init__(f"Person {person_id} has no request for skill {skill_id}.")


class AlreadyOnProfileError(Exception):
    """Raised when requesting a skill that is already Requested or Approved."""

    def __init__(self, skill_id: int):
        self.skill_id = skill_id
        super().__init__(f"Skill {skill_id} is already on this person's profile.")


class CannotCancelError(Exception):
    """Raised when cancelling a person_skill row that is not Requested."""

    def __init__(self, skill_id: int):
        self.skill_id = skill_id
        super().__init__(f"The request for skill {skill_id} cannot be cancelled.")


class MySkillsService:
    def __init__(self, skill_dao: SkillDAO, person_skill_dao: PersonSkillDAO):
        self._skill_dao = skill_dao
        self._person_skill_dao = person_skill_dao

    def list_people(self) -> list[Person]:
        return self._person_skill_dao.list_people()

    def list_my_skills(self, person_id: int) -> list[dict]:
        """A person's skills, whatever their status. Raises
        PersonNotFoundError if the person does not exist."""
        self._require_person(person_id)

        entries = []
        for row in self._person_skill_dao.list_person_skills(person_id):
            skill = self._skill_dao.find_by_id(row.skill_id)
            entries.append(self._to_my_skill_entry(skill, row.status))
        return entries

    def browse(self, person_id: int, search: str | None, skill_type: str | None) -> list[dict]:
        """Approved skills, optionally filtered by name search and type,
        each with this person's status on it (None if they have none)."""
        skills = [s for s in self._skill_dao.find_all() if s.status == SkillStatus.APPROVED.value]

        if search:
            clean_search = search.strip().lower()
            skills = [s for s in skills if clean_search in s.skill_name.lower()]

        if skill_type:
            skills = [s for s in skills if s.skill_type == skill_type]

        entries = []
        for skill in skills:
            row = self._person_skill_dao.find_person_skill(person_id, skill.skill_id)
            entries.append(self._to_browse_entry(skill, row.status if row else None))
        return entries

    def request_skill(self, person_id: int, skill_id: int) -> PersonSkill:
        """Adds the skill to the person as Requested. Raises PersonNotFoundError,
        SkillNotFoundError (missing or Canceled skill), or AlreadyOnProfileError
        (already Requested or Approved). A previously Canceled request is reset
        to Requested instead of being treated as a duplicate."""
        self._require_person(person_id)

        skill = self._skill_dao.find_by_id(skill_id)
        if skill is None or skill.status != SkillStatus.APPROVED.value:
            raise SkillNotFoundError(skill_id)

        existing = self._person_skill_dao.find_person_skill(person_id, skill_id)
        if existing is None:
            new_row = PersonSkill(
                person_id=person_id, skill_id=skill_id, status=PersonSkillStatus.REQUESTED.value
            )
            return self._person_skill_dao.save_person_skill(new_row)

        if existing.status in (PersonSkillStatus.REQUESTED.value, PersonSkillStatus.APPROVED.value):
            raise AlreadyOnProfileError(skill_id)

        existing.status = PersonSkillStatus.REQUESTED.value
        return self._person_skill_dao.update_person_skill(existing)

    def cancel_request(self, person_id: int, skill_id: int) -> PersonSkill:
        """Changes a Requested skill to Canceled. Raises PersonNotFoundError,
        PersonSkillNotFoundError (no request exists), or CannotCancelError
        (the request is not Requested, e.g. it is already Approved)."""
        self._require_person(person_id)

        existing = self._person_skill_dao.find_person_skill(person_id, skill_id)
        if existing is None:
            raise PersonSkillNotFoundError(person_id, skill_id)

        if existing.status != PersonSkillStatus.REQUESTED.value:
            raise CannotCancelError(skill_id)

        existing.status = PersonSkillStatus.CANCELED.value
        return self._person_skill_dao.update_person_skill(existing)

    def _require_person(self, person_id: int) -> Person:
        person = self._person_skill_dao.find_person(person_id)
        if person is None:
            raise PersonNotFoundError(person_id)
        return person

    @staticmethod
    def _to_my_skill_entry(skill, status: str) -> dict:
        return {
            "skillId": skill.skill_id,
            "skillName": skill.skill_name,
            "skillType": skill.skill_type,
            "status": status,
        }

    @staticmethod
    def _to_browse_entry(skill, my_status: str | None) -> dict:
        return {
            "skillId": skill.skill_id,
            "skillName": skill.skill_name,
            "skillType": skill.skill_type,
            "myStatus": my_status,
        }

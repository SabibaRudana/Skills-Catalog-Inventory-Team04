# service.py — all business rules for the skills catalog. The controller
# calls these methods and never touches the DAO or the database directly.

from app.catalog.dao import SkillDAO
from app.catalog.models import Skill, SkillStatus, SkillType

# The order the catalog groups skill types in.
TYPE_ORDER = [SkillType.TECHNOLOGY, SkillType.EXPERIENCE, SkillType.KNOWLEDGE, SkillType.OTHER]


class DuplicateSkillNameError(Exception):
    """Raised when a skill name is already used by another skill."""

    def __init__(self, name: str):
        self.name = name
        super().__init__(f"A skill named {name} already exists.")


class SkillNotFoundError(Exception):
    """Raised when a skill id does not exist."""

    def __init__(self, skill_id: int):
        self.skill_id = skill_id
        super().__init__(f"No skill with id {skill_id}.")


class InvalidSkillNameError(Exception):
    """Raised when a skill name is empty after trimming."""


class CatalogService:
    def __init__(self, dao: SkillDAO):
        self._dao = dao

    def list_skills_by_type(self) -> list[dict]:
        """Every skill, grouped by type, in the fixed type order. Canceled
        skills are included, since the Workforce Planner sees everything."""
        skills = self._dao.find_all()
        groups = []
        for skill_type in TYPE_ORDER:
            skills_of_type = [s for s in skills if s.skill_type == skill_type.value]
            if not skills_of_type:
                continue
            groups.append({
                "skillType": skill_type.value,
                "skills": [self._to_catalog_entry(s) for s in skills_of_type],
            })
        return groups

    def count_resources(self, skill_id: int) -> int:
        """Number of person_skill rows for the skill with status Approved."""
        return self._dao.count_approved_resources(skill_id)

    def get_skill(self, skill_id: int) -> Skill:
        """Fetches one skill. Raises SkillNotFoundError if the id does not exist."""
        skill = self._dao.find_by_id(skill_id)
        if skill is None:
            raise SkillNotFoundError(skill_id)
        return skill

    def add_skill(self, name: str, skill_type: str) -> Skill:
        """Creates a new skill as Approved. Raises InvalidSkillNameError for
        an empty name and DuplicateSkillNameError for a name already in use."""
        clean_name = self._clean_name(name)
        if self._is_name_taken(clean_name):
            raise DuplicateSkillNameError(clean_name)

        skill = Skill(skill_name=clean_name, status=SkillStatus.APPROVED.value, skill_type=skill_type)
        return self._dao.save(skill)

    def update_skill(self, skill_id: int, name: str, skill_type: str, status: str) -> Skill:
        """The one method for every edit, including cancelling (status becomes
        Canceled) and restoring (status becomes Approved again)."""
        skill = self._dao.find_by_id(skill_id)
        if skill is None:
            raise SkillNotFoundError(skill_id)

        clean_name = self._clean_name(name)
        if self._is_name_taken(clean_name, exclude_skill_id=skill_id):
            raise DuplicateSkillNameError(clean_name)

        skill.skill_name = clean_name
        skill.skill_type = skill_type
        skill.status = status
        return self._dao.update(skill)

    def _is_name_taken(self, name: str, exclude_skill_id: int | None = None) -> bool:
        """Case insensitive match after trimming. Skips exclude_skill_id so
        editing a skill without renaming it is never treated as a duplicate."""
        existing = self._dao.find_by_name(name)
        if existing is None:
            return False
        return existing.skill_id != exclude_skill_id

    @staticmethod
    def _clean_name(name: str) -> str:
        clean_name = name.strip()
        if not clean_name:
            raise InvalidSkillNameError("Skill name cannot be empty.")
        return clean_name

    def _to_catalog_entry(self, skill: Skill) -> dict:
        return {
            "skillId": skill.skill_id,
            "skillName": skill.skill_name,
            "status": skill.status,
            "resourceCount": self.count_resources(skill.skill_id),
        }

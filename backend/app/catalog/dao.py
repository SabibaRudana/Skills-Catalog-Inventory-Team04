# dao.py — talks to storage for the Skill table. CatalogService only ever
# calls these methods, never SQL or storage details directly.

from abc import ABC, abstractmethod
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.catalog.models import PersonSkill, PersonSkillStatus, Skill


class SkillDAO(ABC):
    """What CatalogService needs from storage. PostgresSkillDAO and
    InMemorySkillDAO both implement this the same way."""

    @abstractmethod
    def find_all(self) -> list[Skill]:
        ...

    @abstractmethod
    def find_by_id(self, skill_id: int) -> Optional[Skill]:
        ...

    @abstractmethod
    def find_by_name(self, name: str) -> Optional[Skill]:
        ...

    @abstractmethod
    def count_approved_resources(self, skill_id: int) -> int:
        ...

    @abstractmethod
    def save(self, skill: Skill) -> Skill:
        ...

    @abstractmethod
    def update(self, skill: Skill) -> Skill:
        ...


class InMemorySkillDAO(SkillDAO):
    """Keeps skills in a plain list instead of a database. Used by the unit
    tests for CatalogService so they do not need PostgreSQL running."""

    def __init__(self):
        self._skills: list[Skill] = []
        self._next_id = 1
        # Each item is (person_id, skill_id, status), for resource counts.
        self._person_skills: list[tuple[int, int, str]] = []

    def find_all(self) -> list[Skill]:
        return list(self._skills)

    def find_by_id(self, skill_id: int) -> Optional[Skill]:
        for skill in self._skills:
            if skill.skill_id == skill_id:
                return skill
        return None

    def find_by_name(self, name: str) -> Optional[Skill]:
        for skill in self._skills:
            if skill.skill_name.strip().lower() == name.strip().lower():
                return skill
        return None

    def count_approved_resources(self, skill_id: int) -> int:
        return sum(
            1
            for (_, s_id, status) in self._person_skills
            if s_id == skill_id and status == PersonSkillStatus.APPROVED.value
        )

    def save(self, skill: Skill) -> Skill:
        skill.skill_id = self._next_id
        self._next_id += 1
        self._skills.append(skill)
        return skill

    def update(self, skill: Skill) -> Skill:
        # The skill object passed in is already the one stored in
        # self._skills (find_by_id returns the same instance), so there is
        # nothing extra to do here beyond handing it back.
        return skill

    def add_person_skill(self, person_id: int, skill_id: int, status: str) -> None:
        """Test helper: adds a person_skill row so resource counts have something to count."""
        self._person_skills.append((person_id, skill_id, status))


class PostgresSkillDAO(SkillDAO):
    """Talks to the real skill and person_skill tables through SQLAlchemy."""

    def __init__(self, db: Session):
        self._db = db

    def find_all(self) -> list[Skill]:
        return self._db.query(Skill).all()

    def find_by_id(self, skill_id: int) -> Optional[Skill]:
        return self._db.get(Skill, skill_id)

    def find_by_name(self, name: str) -> Optional[Skill]:
        return (
            self._db.query(Skill)
            .filter(func.lower(Skill.skill_name) == name.strip().lower())
            .first()
        )

    def count_approved_resources(self, skill_id: int) -> int:
        return (
            self._db.query(PersonSkill)
            .filter(
                PersonSkill.skill_id == skill_id,
                PersonSkill.status == PersonSkillStatus.APPROVED.value,
            )
            .count()
        )

    def save(self, skill: Skill) -> Skill:
        self._db.add(skill)
        self._db.commit()
        self._db.refresh(skill)
        return skill

    def update(self, skill: Skill) -> Skill:
        self._db.commit()
        self._db.refresh(skill)
        return skill

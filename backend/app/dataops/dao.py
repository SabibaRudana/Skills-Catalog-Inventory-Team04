# dao.py — talks to storage for the Business Operations import/export
# page. DataOpsService only ever calls these methods, never SQL directly.

from abc import ABC, abstractmethod
from typing import Optional

from app.catalog.models import PersonSkill, Skill
from app.myskills.models import Person


class DataOpsDAO(ABC):
    """What DataOpsService needs from storage. PostgresDataOpsDAO and
    InMemoryDataOpsDAO both implement this the same way."""

    @abstractmethod
    def list_all_skills(self) -> list[Skill]:
        ...

    @abstractmethod
    def list_all_people(self) -> list[Person]:
        ...

    @abstractmethod
    def list_all_person_skills(self) -> list[PersonSkill]:
        ...

    @abstractmethod
    def find_skill_by_name(self, name: str) -> Optional[Skill]:
        ...

    @abstractmethod
    def find_people_by_name(self, name: str) -> list[Person]:
        ...

    @abstractmethod
    def find_person_skill(self, person_id: int, skill_id: int) -> Optional[PersonSkill]:
        ...

    @abstractmethod
    def save_skill(self, skill: Skill) -> Skill:
        ...

    @abstractmethod
    def save_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        ...

    @abstractmethod
    def update_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        ...


class InMemoryDataOpsDAO(DataOpsDAO):
    """Keeps skills, people and person_skill rows in plain lists instead
    of a database. Used by the unit tests for DataOpsService."""

    def __init__(self):
        self._skills: list[Skill] = []
        self._next_skill_id = 1
        self._people: list[Person] = []
        self._person_skills: list[PersonSkill] = []

    def list_all_skills(self) -> list[Skill]:
        return list(self._skills)

    def list_all_people(self) -> list[Person]:
        return list(self._people)

    def list_all_person_skills(self) -> list[PersonSkill]:
        return list(self._person_skills)

    def find_skill_by_name(self, name: str) -> Optional[Skill]:
        clean = name.strip().lower()
        return next((s for s in self._skills if s.skill_name.strip().lower() == clean), None)

    def find_people_by_name(self, name: str) -> list[Person]:
        clean = name.strip().lower()
        return [p for p in self._people if p.person_name.strip().lower() == clean]

    def find_person_skill(self, person_id: int, skill_id: int) -> Optional[PersonSkill]:
        return next(
            (
                ps
                for ps in self._person_skills
                if ps.person_id == person_id and ps.skill_id == skill_id
            ),
            None,
        )

    def save_skill(self, skill: Skill) -> Skill:
        skill.skill_id = self._next_skill_id
        self._next_skill_id += 1
        self._skills.append(skill)
        return skill

    def save_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        self._person_skills.append(person_skill)
        return person_skill

    def update_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        # The object passed in is already the one stored in
        # self._person_skills (find_person_skill returns the same
        # instance), so there is nothing extra to do here.
        return person_skill

    def add_skill(self, name: str, skill_type: str, status: str = "Approved") -> Skill:
        """Test helper: adds a catalog skill and returns it."""
        return self.save_skill(Skill(skill_name=name, skill_type=skill_type, status=status))

    def add_person(self, person_id: int, person_name: str) -> Person:
        """Test helper: adds a person."""
        person = Person(person_id=person_id, person_name=person_name)
        self._people.append(person)
        return person

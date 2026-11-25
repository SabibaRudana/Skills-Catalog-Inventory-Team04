# service.py — all business rules for the Organizational Leader pages
# (OL-01, OL-02). The controller calls these methods and never touches the
# DAO directly.

from typing import Optional

from app.catalog.models import SkillStatus
from app.catalog.service import SkillNotFoundError
from app.myskills.models import Person
from app.myskills.service import PersonNotFoundError
from app.orgview.dao import OrgViewDAO


class OrgViewService:
    def __init__(self, dao: OrgViewDAO):
        self._dao = dao

    def list_org_skills(self, person_id: int) -> dict:
        """OL-01: approved skills with how many people in the leader's
        organization have each approved, most people first, then by name.
        Raises PersonNotFoundError if the person does not exist."""
        organization_id, organization_name = self._get_organization(person_id)
        people = self._dao.list_people_in_organization(organization_id)
        approved = self._dao.list_approved_person_skills_in_organization(organization_id)

        counts: dict[int, int] = {}
        for row in approved:
            counts[row.skill_id] = counts.get(row.skill_id, 0) + 1

        skills = [
            {
                "skillId": skill.skill_id,
                "skillName": skill.skill_name,
                "skillType": skill.skill_type,
                "peopleCount": counts.get(skill.skill_id, 0),
            }
            for skill in self._dao.list_approved_skills()
        ]
        skills.sort(key=lambda s: (-s["peopleCount"], s["skillName"].lower()))

        return {
            "organizationName": organization_name,
            "peopleCount": len(people),
            "skills": skills,
        }

    def list_people_with_skill(self, person_id: int, skill_id: int) -> dict:
        """OL-02: people in the leader's organization with the skill
        approved, sorted by name. Raises PersonNotFoundError if the person
        does not exist, or SkillNotFoundError if the skill does not exist
        or is Canceled."""
        organization_id, organization_name = self._get_organization(person_id)

        skill = self._dao.find_skill(skill_id)
        if skill is None or skill.status != SkillStatus.APPROVED.value:
            raise SkillNotFoundError(skill_id)

        people_by_id = {p.person_id: p for p in self._dao.list_people_in_organization(organization_id)}
        rows = [
            row for row in self._dao.list_approved_person_skills_in_organization(organization_id)
            if row.skill_id == skill_id
        ]

        people = []
        for row in rows:
            member = people_by_id.get(row.person_id)
            if member is None:
                continue
            people.append({
                "personId": member.person_id,
                "personName": member.person_name,
                "managerName": self._manager_name(member.manager_person_id),
            })
        people.sort(key=lambda p: p["personName"].lower())

        return {
            "organizationName": organization_name,
            "skillName": skill.skill_name,
            "skillType": skill.skill_type,
            "peopleCount": len(people),
            "people": people,
        }

    def _get_organization(self, person_id: int) -> tuple[Optional[int], Optional[str]]:
        person = self._require_person(person_id)
        return person.organization_id, self._dao.organization_name(person.organization_id)

    def _require_person(self, person_id: int) -> Person:
        person = self._dao.find_person(person_id)
        if person is None:
            raise PersonNotFoundError(person_id)
        return person

    def _manager_name(self, manager_person_id: Optional[int]) -> Optional[str]:
        if manager_person_id is None:
            return None
        manager = self._dao.find_person(manager_person_id)
        return manager.person_name if manager else None

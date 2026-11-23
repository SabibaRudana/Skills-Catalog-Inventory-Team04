// api.js — all data access for the Workforce Planner skills catalog.
//
// This talks to the real backend over fetch(). Function names and the
// shape of the skill objects they return are unchanged from the earlier
// localStorage version, so the pages that call them did not need to change
// beyond awaiting a promise.

const API_BASE = '/api';

// The backend uses skillId/skillName/skillType; the pages expect id/name/type.
function toSkill(apiSkill, type) {
  return {
    id: apiSkill.skillId,
    name: apiSkill.skillName,
    type: type || apiSkill.skillType,
    status: apiSkill.status,
    resourceCount: apiSkill.resourceCount,
  };
}

// Returns every skill as a flat list, for the catalog page.
async function getCatalog() {
  const response = await fetch(`${API_BASE}/skills`);
  const groups = await response.json();

  const skills = [];
  for (const group of groups) {
    for (const skill of group.skills) {
      skills.push(toSkill(skill, group.skillType));
    }
  }
  return skills;
}

// Returns one skill by id, or undefined if it does not exist.
async function getSkill(id) {
  const response = await fetch(`${API_BASE}/skills/${id}`);
  if (response.status === 404) {
    return undefined;
  }
  return toSkill(await response.json());
}

// Adds a new skill as Approved. Returns the saved skill, or
// { error: 'DUPLICATE_NAME' } if the name is already used.
async function addSkill(name, type) {
  const response = await fetch(`${API_BASE}/skills`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ skillName: name, skillType: type }),
  });

  if (response.status === 409) {
    return { error: 'DUPLICATE_NAME' };
  }
  return toSkill(await response.json());
}

// Updates an existing skill's name, type and status. Returns the saved
// skill, or { error: 'DUPLICATE_NAME' } if the new name is already used by
// a different skill.
async function updateSkill(id, name, type, status) {
  const response = await fetch(`${API_BASE}/skills/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ skillName: name, skillType: type, status }),
  });

  if (response.status === 409) {
    return { error: 'DUPLICATE_NAME' };
  }
  return toSkill(await response.json());
}

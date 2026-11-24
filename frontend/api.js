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

// --- General User: My Skills and Browse Skills ---

// Returns every person, for the "Viewing as" dropdown.
async function getPeople() {
  const response = await fetch(`${API_BASE}/people`);
  return response.json();
}

// Returns one person's own skills, whatever their status.
async function getMySkills(personId) {
  const response = await fetch(`${API_BASE}/people/${personId}/skills`);
  return response.json();
}

// Returns the Approved catalog, optionally filtered by name search and
// type, each with this person's status on it (null if they have none).
async function browseSkills(personId, search, skillType) {
  const params = new URLSearchParams({ personId });
  if (search) params.set('search', search);
  if (skillType) params.set('skillType', skillType);

  const response = await fetch(`${API_BASE}/browse-skills?${params}`);
  return response.json();
}

// Adds the skill to the person as Requested. Returns the saved row, or
// { error: 'ALREADY_ON_PROFILE' } if it is already Requested or Approved.
async function requestSkill(personId, skillId) {
  const response = await fetch(`${API_BASE}/people/${personId}/skills`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ skillId: Number(skillId) }),
  });

  if (response.status === 409) {
    return { error: 'ALREADY_ON_PROFILE' };
  }
  return response.json();
}

// Changes a Requested skill to Canceled. Returns the saved row, or
// { error: 'CANNOT_CANCEL' } if it is not currently Requested.
async function cancelRequest(personId, skillId) {
  const response = await fetch(`${API_BASE}/people/${personId}/skills/${skillId}/cancel`, {
    method: 'PUT',
  });

  if (response.status === 409) {
    return { error: 'CANNOT_CANCEL' };
  }
  return response.json();
}

// --- Resource Manager: My team, team member profile, pending requests ---

// Returns a manager's direct reports, with approved and pending skill
// counts. If search is given, only people with a matching Approved skill
// are included.
async function getTeam(managerId, search) {
  const params = new URLSearchParams();
  if (search) params.set('search', search);

  const query = params.toString();
  const response = await fetch(`${API_BASE}/managers/${managerId}/team${query ? `?${query}` : ''}`);
  return response.json();
}

// Returns one team member's skills, or { error: 'NOT_DIRECT_REPORT' } if
// they are not this manager's direct report.
async function getMemberSkills(managerId, personId) {
  const response = await fetch(`${API_BASE}/managers/${managerId}/team/${personId}/skills`);
  if (response.status === 403) {
    return { error: 'NOT_DIRECT_REPORT' };
  }
  return response.json();
}

// Returns the Approved skills a team member does not already have
// Requested or Approved.
async function getAssignableSkills(managerId, personId) {
  const response = await fetch(`${API_BASE}/managers/${managerId}/team/${personId}/assignable-skills`);
  if (response.status === 403) {
    return { error: 'NOT_DIRECT_REPORT' };
  }
  return response.json();
}

// Adds a skill to a team member, Approved right away. Returns the saved
// entry, or { error: 'ALREADY_APPROVED' } if they already have it.
async function addTeamSkill(managerId, personId, skillId) {
  const response = await fetch(`${API_BASE}/managers/${managerId}/team/${personId}/skills`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ skillId: Number(skillId) }),
  });

  if (response.status === 409) {
    return { error: 'ALREADY_APPROVED' };
  }
  return response.json();
}

// Approves, rejects, removes or brings back a team member's skill.
// Returns the saved entry, or { error: 'INVALID_CHANGE' } if that change
// is not allowed from its current status.
async function changeTeamSkillStatus(managerId, personId, skillId, status) {
  const response = await fetch(`${API_BASE}/managers/${managerId}/team/${personId}/skills/${skillId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  });

  if (response.status === 409) {
    return { error: 'INVALID_CHANGE' };
  }
  return response.json();
}

// Returns every Requested skill across a manager's direct reports.
async function getPendingRequests(managerId) {
  const response = await fetch(`${API_BASE}/managers/${managerId}/pending-requests`);
  return response.json();
}

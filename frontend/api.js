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

// --- Business Operations: import and export ---

// Uploads a skills file. Returns { added, skipped, rejected }, or
// { error: 'UNSUPPORTED_FILE' | 'MISSING_COLUMN', message } on a 422.
async function importSkillsFile(file) {
  const formData = new FormData();
  formData.append('file', file);
  const response = await fetch(`${API_BASE}/imports/skills`, { method: 'POST', body: formData });
  const body = await response.json();
  return response.status === 422 ? { error: body.error, message: body.message } : body;
}

// Uploads a resource skills file. Same return shape as importSkillsFile.
async function importResourceSkillsFile(file) {
  const formData = new FormData();
  formData.append('file', file);
  const response = await fetch(`${API_BASE}/imports/resource-skills`, { method: 'POST', body: formData });
  const body = await response.json();
  return response.status === 422 ? { error: body.error, message: body.message } : body;
}

// The download URL for an export. dataset is 'catalog' or 'inventory'.
// status is optional; omit it (or pass 'All') for no filter.
function getExportUrl(dataset, status) {
  const path = dataset === 'catalog' ? 'skills-catalog' : 'skills-inventory';
  const query = status && status !== 'All' ? `?status=${encodeURIComponent(status)}` : '';
  return `${API_BASE}/exports/${path}${query}`;
}

// api.js — all data access for the Workforce Planner skills catalog.
//
// There is no backend yet, so this file keeps the 12 sample skills in the
// browser's localStorage. Only this file should read or write that storage.
// Later, each function body here will be swapped for a real fetch() call to
// the backend API, but the function names and return shapes will stay the same.

const STORAGE_KEY = 'skillsCatalog';

// The 12 sample skills from SCREENS.md, with made up resource counts.
const SEED_SKILLS = [
  { id: 1, name: 'Java', type: 'Technology', status: 'Approved', resourceCount: 42 },
  { id: 2, name: 'C++', type: 'Technology', status: 'Approved', resourceCount: 18 },
  { id: 3, name: 'ECCP', type: 'Technology', status: 'Canceled', resourceCount: 3 },
  { id: 4, name: 'Data Storage', type: 'Technology', status: 'Approved', resourceCount: 27 },
  { id: 5, name: 'Project Management', type: 'Experience', status: 'Approved', resourceCount: 35 },
  { id: 6, name: 'Operating Metrics', type: 'Experience', status: 'Approved', resourceCount: 12 },
  { id: 7, name: 'Data Processing', type: 'Experience', status: 'Approved', resourceCount: 22 },
  { id: 8, name: 'Product Feature Design', type: 'Experience', status: 'Approved', resourceCount: 9 },
  { id: 9, name: 'Scrum Master', type: 'Knowledge', status: 'Approved', resourceCount: 14 },
  { id: 10, name: 'QA Testing', type: 'Knowledge', status: 'Approved', resourceCount: 31 },
  { id: 11, name: 'Industry APIs', type: 'Knowledge', status: 'Approved', resourceCount: 16 },
  { id: 12, name: 'Agentic AI', type: 'Other', status: 'Approved', resourceCount: 8 },
];

// Reads the skill list from localStorage, seeding it with the sample data
// the first time the app runs.
function loadSkills() {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(SEED_SKILLS));
    return SEED_SKILLS.slice();
  }
  return JSON.parse(raw);
}

function saveSkills(skills) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(skills));
}

// Two names count as the same skill name if they match after trimming
// spaces and ignoring capital letters.
function namesMatch(a, b) {
  return a.trim().toLowerCase() === b.trim().toLowerCase();
}

// Finds the next free id by taking the highest existing id and adding one.
function nextId(skills) {
  let max = 0;
  for (const skill of skills) {
    if (skill.id > max) max = skill.id;
  }
  return max + 1;
}

// Returns every skill, for the catalog page.
function getCatalog() {
  return loadSkills();
}

// Returns one skill by id, or undefined if it does not exist.
function getSkill(id) {
  const skills = loadSkills();
  return skills.find((skill) => skill.id === Number(id));
}

// Adds a new skill as Approved. Returns the saved skill, or
// { error: 'DUPLICATE_NAME' } if the name is already used.
function addSkill(name, type) {
  const skills = loadSkills();
  const duplicate = skills.some((skill) => namesMatch(skill.name, name));
  if (duplicate) {
    return { error: 'DUPLICATE_NAME' };
  }

  const newSkill = {
    id: nextId(skills),
    name: name.trim(),
    type,
    status: 'Approved',
    resourceCount: 0,
  };
  skills.push(newSkill);
  saveSkills(skills);
  return newSkill;
}

// Updates an existing skill's name, type and status. Returns the saved
// skill, or { error: 'DUPLICATE_NAME' } if the new name is already used by
// a different skill.
function updateSkill(id, name, type, status) {
  const skills = loadSkills();
  const target = skills.find((skill) => skill.id === Number(id));
  if (!target) {
    return { error: 'NOT_FOUND' };
  }

  const duplicate = skills.some(
    (skill) => skill.id !== target.id && namesMatch(skill.name, name)
  );
  if (duplicate) {
    return { error: 'DUPLICATE_NAME' };
  }

  target.name = name.trim();
  target.type = type;
  target.status = status;
  saveSkills(skills);
  return target;
}

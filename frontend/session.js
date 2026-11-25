// session.js — the shared "who is signed in" logic. There are no
// passwords and no server session: signing in just saves the chosen
// person in the browser's localStorage. See LOGIN-2.md.

const SESSION_KEYS = {
  personId: 'personId',
  personName: 'personName',
  isAdmin: 'isAdmin',
  isManager: 'isManager',
};

// Returns { personId, personName, isAdmin, isManager }, or null if nobody is signed in.
function getSession() {
  const personId = localStorage.getItem(SESSION_KEYS.personId);
  const personName = localStorage.getItem(SESSION_KEYS.personName);

  if (!personId || !personName) {
    return null;
  }

  return {
    personId,
    personName,
    isAdmin: localStorage.getItem(SESSION_KEYS.isAdmin) === 'true',
    isManager: localStorage.getItem(SESSION_KEYS.isManager) === 'true',
  };
}

// Saves the chosen person as signed in and goes to My skills.
function signIn(person) {
  localStorage.setItem(SESSION_KEYS.personId, person.personId);
  localStorage.setItem(SESSION_KEYS.personName, person.personName);
  localStorage.setItem(SESSION_KEYS.isAdmin, String(person.isAdmin));
  localStorage.setItem(SESSION_KEYS.isManager, String(Boolean(person.isManager)));
  window.location.href = 'my-skills.html';
}

// Clears the signed in person and goes back to the sign in page.
function signOut() {
  localStorage.removeItem(SESSION_KEYS.personId);
  localStorage.removeItem(SESSION_KEYS.personName);
  localStorage.removeItem(SESSION_KEYS.isAdmin);
  localStorage.removeItem(SESSION_KEYS.isManager);
  window.location.href = 'login.html';
}

// For pages that anyone signed in can use. Redirects to the sign in page
// and returns null if nobody is signed in.
function requireSignIn() {
  const session = getSession();
  if (!session) {
    window.location.href = 'login.html';
    return null;
  }
  return session;
}

// For pages only an admin can use. Redirects to the sign in page if
// nobody is signed in, or to My skills if the signed in person is not
// an admin. Returns null in both cases, or the session otherwise.
function requireAdmin() {
  const session = requireSignIn();
  if (!session) {
    return null;
  }
  if (!session.isAdmin) {
    window.location.href = 'my-skills.html';
    return null;
  }
  return session;
}

// For the Resource Manager pages: only people with direct reports. Redirects
// to the sign in page if nobody is signed in, or to My skills otherwise.
function requireManager() {
  const session = requireSignIn();
  if (!session) {
    return null;
  }
  if (!session.isManager) {
    window.location.href = 'my-skills.html';
    return null;
  }
  return session;
}

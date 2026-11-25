// header.js — builds the shared signed-in header, so its markup lives in
// one place instead of being copied into every page. Each page's own
// <header> only needs an empty <div class="header-right" id="header-right">
// for this to fill in.

const HEADER_ITEMS = [
  { page: 'my-skills', label: 'My skills', href: 'my-skills.html', adminOnly: false },
  { page: 'resource-manager', label: 'Resource Manager', href: 'team.html', managerOnly: true },
  { page: 'workforce-planner', label: 'Workforce Planner', href: 'index.html', adminOnly: true },
  { page: 'business-operations', label: 'Business Operations', href: 'import-export.html', adminOnly: true },
  { page: 'organizational-leader', label: 'Organizational Leader', href: 'org-skills.html', adminOnly: false },
];

// Fills in "Signed in as {name}", then My skills / Resource Manager (only
// for someone with direct reports) / Workforce Planner / Business
// Operations (the last two only for an admin) / Organizational Leader
// (everyone), then Sign out, always in that fixed order. activePage marks
// which one (if any) is the current page, shown as a box instead of a link.
function renderHeader(activePage) {
  const session = getSession();
  if (!session) return;

  const items = HEADER_ITEMS.filter(
    (item) => (!item.adminOnly || session.isAdmin) && (!item.managerOnly || session.isManager)
  )
    .map((item) =>
      item.page === activePage
        ? `<span class="header-badge" aria-current="page">${item.label}</span>`
        : `<a class="header-link" href="${item.href}">${item.label}</a>`
    )
    .join('');

  document.getElementById('header-right').innerHTML = `
    <span>Signed in as&nbsp;<strong>${session.personName}</strong></span>
    ${items}
    <button type="button" class="header-signout-btn" id="signout-btn">Sign out</button>
  `;

  document.getElementById('signout-btn').addEventListener('click', signOut);
}

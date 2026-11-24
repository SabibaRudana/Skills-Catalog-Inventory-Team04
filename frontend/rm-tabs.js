// rm-tabs.js — the shared tab bar for the Resource Manager pages (team,
// team member, pending requests, find by skill), so the four pages do not
// each copy the same markup.

const RM_TABS = [
  { id: 'team', label: 'My team', href: 'team.html' },
  { id: 'pending', label: 'Pending requests', href: 'pending.html' },
  { id: 'find', label: 'Find by skill', href: 'find.html' },
];

// Renders the tab bar into the element with id "rm-tabs", marking
// activeTabId as the current page. Returns the current waiting count, so
// the calling page can reuse it without a second fetch.
async function renderRMTabs(activeTabId, managerId) {
  const pending = await getPendingRequests(managerId);
  const waitingCount = pending.length;

  const container = document.getElementById('rm-tabs');
  container.innerHTML = RM_TABS.map((tab) => {
    const isActive = tab.id === activeTabId;
    const countBadge =
      tab.id === 'pending' ? ` <span class="rm-tab-count" id="rm-tab-pending-count">${waitingCount}</span>` : '';
    return `
      <a
        class="rm-tab${isActive ? ' rm-tab-active' : ''}"
        href="${tab.href}"
        ${isActive ? 'aria-current="page"' : ''}
      >${tab.label}${countBadge}</a>
    `;
  }).join('');

  return waitingCount;
}

// Lets a page (pending.html) update the tab's waiting count in place,
// instead of re-rendering the whole tab bar, after a request is decided.
function updateRMPendingTabCount(delta) {
  const badge = document.getElementById('rm-tab-pending-count');
  if (!badge) return;
  badge.textContent = String(Number(badge.textContent) + delta);
}

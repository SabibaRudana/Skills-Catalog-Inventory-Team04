// rm-tabs.js — shared pieces for the Resource Manager pages: the tab bar
// (My team, Pending requests, Find by skill), a confirmation dialog, and
// small display helpers.

const RM_TABS = [
  { id: 'team', label: 'My team', href: 'team.html' },
  { id: 'pending', label: 'Pending requests', href: 'pending.html' },
  { id: 'find', label: 'Find by skill', href: 'find.html' },
];

// Renders the tab bar into #rm-tabs, with the waiting count on Pending requests.
async function renderRMTabs(activeTabId, managerId) {
  const pending = await getPendingRequests(managerId);
  const waitingCount = Array.isArray(pending) ? pending.length : 0;

  document.getElementById('rm-tabs').innerHTML = RM_TABS.map((tab) => {
    const isActive = tab.id === activeTabId;
    const badge = tab.id === 'pending'
      ? ` <span class="rm-tab-count" id="rm-tab-pending-count">${waitingCount}</span>`
      : '';
    return `<a class="rm-tab${isActive ? ' rm-tab-active' : ''}" href="${tab.href}"${isActive ? ' aria-current="page"' : ''}>${tab.label}${badge}</a>`;
  }).join('');
  return waitingCount;
}

// Changes the waiting count on the tab without redrawing it.
function updateRMPendingTabCount(delta) {
  const badge = document.getElementById('rm-tab-pending-count');
  if (badge) badge.textContent = String(Math.max(0, Number(badge.textContent) + delta));
}

// Escapes text before putting it into HTML.
function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[c]);
}

// "Nov 24, 2026", or a dash when there is no date.
function formatDate(iso) {
  if (!iso) return '–';
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

// A row of bars showing proficiency, then its name (e.g. ■■□ Intermediate).
function proficiencyMeter(rank, name, levelCount) {
  if (!rank) return '<span class="not-on-profile">–</span>';
  const total = levelCount || 3;
  const bars = Array.from({ length: total }, (_, i) => `<span class="meter-bar${i < rank ? ' on' : ''}"></span>`).join('');
  return `<span class="meter-wrap"><span class="meter" aria-hidden="true">${bars}</span>${esc(name)}</span>`;
}

// Shows a message above the page content. kind is 'success' or 'error'.
function showMessage(slotId, kind, text) {
  const slot = document.getElementById(slotId);
  slot.innerHTML = kind === 'success'
    ? `<div class="success-note">${esc(text)}</div>`
    : `<div class="alert" role="alert"><span>${esc(text)}</span></div>`;
  slot.scrollIntoView({ block: 'nearest' });
}

// A confirmation dialog. Options:
//   title, message, confirmLabel, danger (red button),
//   noteLabel (adds an optional text box),
//   levels + level (adds a proficiency slider; levels is [{ rank, name }]).
// Resolves to { confirmed, note, level }.
function rmDialog(options) {
  return new Promise((resolve) => {
    const dialog = document.createElement('dialog');
    dialog.className = 'rm-dialog';

    const slider = options.levels
      ? `
        <div class="form-group">
          <label for="rm-dialog-level">Proficiency: <strong id="rm-dialog-level-name"></strong></label>
          <input type="range" id="rm-dialog-level" min="1" max="${options.levels.length}" step="1" value="${options.level || 1}">
          <div class="rm-slider-labels">${options.levels.map((l) => `<span>${esc(l.name)}</span>`).join('')}</div>
        </div>`
      : '';
    const note = options.noteLabel
      ? `
        <div class="form-group">
          <label for="rm-dialog-note">${esc(options.noteLabel)} <span class="hint-inline">(optional)</span></label>
          <textarea id="rm-dialog-note" rows="3" maxlength="500"></textarea>
        </div>`
      : '';

    dialog.innerHTML = `
      <form method="dialog">
        <h2 class="card-title">${esc(options.title)}</h2>
        <p>${options.message || ''}</p>
        ${slider}
        ${note}
        <div class="form-actions">
          <button type="submit" value="confirm" class="btn ${options.danger ? 'btn-danger' : 'btn-primary'}">${esc(options.confirmLabel || 'Confirm')}</button>
          <button type="submit" value="cancel" class="btn btn-secondary">Cancel</button>
        </div>
      </form>
    `;
    document.body.appendChild(dialog);

    const levelInput = dialog.querySelector('#rm-dialog-level');
    if (levelInput) {
      const showName = () => {
        const level = options.levels[Number(levelInput.value) - 1];
        dialog.querySelector('#rm-dialog-level-name').textContent = level ? level.name : '';
      };
      levelInput.addEventListener('input', showName);
      showName();
    }

    dialog.addEventListener('close', () => {
      const noteInput = dialog.querySelector('#rm-dialog-note');
      resolve({
        confirmed: dialog.returnValue === 'confirm',
        note: noteInput ? noteInput.value.trim() : '',
        level: levelInput ? Number(levelInput.value) : null,
      });
      dialog.remove();
    });
    dialog.showModal();
  });
}

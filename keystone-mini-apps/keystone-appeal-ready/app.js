const AG = window.AntiGem;
const $ = (id) => document.getElementById(id);

const PLAN_TYPES = ['commercial', 'pennie', 'erisa', 'medicare', 'medicaid', 'unknown'];

const STATUTES = [
  { key: 'act52', name: 'Act 52 of 2025 (SB 88)', topic: 'Diagnostic breast imaging cost-sharing', start: '2025-06-13', end: '2035-12-31', applicable: ['commercial', 'pennie'], excluded: ['erisa', 'medicare', 'medicaid'] },
  { key: 'act85', name: 'Act 85 of 2026 (HB 2464)', topic: 'SUD / behavioral health parity', start: '2026-12-21', end: '2035-12-31', applicable: ['commercial', 'pennie'], excluded: ['erisa', 'medicare', 'medicaid'] },
  { key: 'act68', name: 'Act 68 of 1998, Art. XXI', topic: 'Internal appeal and external review', start: '1999-01-01', end: '2035-12-31', applicable: ['commercial', 'pennie'], excluded: [] },
];

// Contrarian Angle: conditional applicability, never an overconfident boolean.
function evaluateStatute(statute, planType, serviceDate) {
  if (!serviceDate) return { state: 'inconclusive', reason: 'no service date entered' };
  if (serviceDate < statute.start || serviceDate > statute.end) {
    return { state: 'inapplicable', reason: 'outside effective window ' + statute.start + ' to ' + statute.end };
  }
  if (statute.excluded.includes(planType)) {
    return { state: 'inapplicable', reason: 'plan type "' + planType + '" is excluded (federal program or ERISA self-funded)' };
  }
  if (!PLAN_TYPES.includes(planType) || planType === 'unknown') {
    return { state: 'inconclusive', reason: 'verify plan regulatory type' };
  }
  if (statute.applicable.includes(planType)) {
    return { state: 'applicable', reason: 'state-regulated plan inside effective window' };
  }
  return { state: 'inconclusive', reason: 'plan type not classified' };
}

const TEMPLATES = [
  {
    id: 'cost-share',
    label: 'Cost-share',
    sub: 'Improper cost-sharing on preventive or diagnostic services (Act 52 model)',
    items: [
      { key: 'eob', label: 'Explanation of Benefits (EOB)', note: 'Shows billed, applied deductible, copay or coinsurance' },
      { key: 'itemized', label: 'Itemized provider statement / superbill', note: 'With CPT/HCPCS and ICD-10 codes' },
      { key: 'order', label: 'Clinical order or risk documentation', note: 'Imaging order or risk assessment when relevant' },
      { key: 'variance', label: 'Cost-share variance calculation', note: 'Billed vs expected in-network share' },
    ],
  },
  {
    id: 'sud',
    label: 'SUD / parity',
    sub: 'Behavioral health / SUD necessity and parity (Act 85 model)',
    items: [
      { key: 'cert', label: 'Clinician certification and referral', note: 'License, certification date, level of care requested' },
      { key: 'notes', label: 'Clinical notes / ASAM criteria summary', note: 'Plus the denial or authorization notice' },
      { key: 'nqtl', label: 'Comparable benefit / NQTL record', note: 'If challenging limits or prior authorization' },
      { key: 'denial', label: 'Denial reference ID documented', note: 'From the plan notice' },
    ],
  },
  {
    id: 'appeal',
    label: 'Appeal / review',
    sub: 'Internal appeal and external review escalation (Act 68 model)',
    items: [
      { key: 'abd', label: 'Adverse benefit determination letter', note: 'With denial date and CARC/RARC codes' },
      { key: 'eob', label: 'EOB or claim denial summary', note: 'Plus treating clinician support records' },
      { key: 'rep', label: 'Authorized representative / release form', note: 'Only if filed by a representative' },
      { key: 'expedited', label: 'Physician certification for expedited review', note: 'Only if requesting expedited review' },
    ],
  },
];

let templateId = 'cost-share';
let checks = {};
let saved = [];

function currentTemplate() { return TEMPLATES.find((t) => t.id === templateId); }

function renderChips() {
  const box = $('templateChips');
  box.innerHTML = '';
  for (const t of TEMPLATES) {
    const b = document.createElement('button');
    b.className = 'ag-chip' + (t.id === templateId ? ' is-selected' : '');
    b.textContent = t.label;
    b.onclick = () => {
      templateId = t.id;
      checks = {};
      renderChips();
      renderChecklist();
      renderApplicability();
      AG.device.haptic('selection');
    };
    box.appendChild(b);
  }
  $('templateSub').textContent = currentTemplate().sub;
}

function renderChecklist() {
  const t = currentTemplate();
  const box = $('checklist');
  box.innerHTML = '';
  let done = 0;
  for (const item of t.items) {
    const checked = !!checks[item.key];
    if (checked) done += 1;
    const row = document.createElement('label');
    row.className = 'check-row';
    row.innerHTML =
      '<input type="checkbox" class="ag-checkbox"' + (checked ? ' checked' : '') + '>' +
      '<span class="check-body"><span>' + item.label + '</span><div class="check-note">' + item.note + '</div></span>';
    row.querySelector('input').onchange = (e) => {
      checks[item.key] = e.target.checked;
      AG.device.haptic('light');
      updateProgress();
    };
    box.appendChild(row);
  }
  updateProgress();
}

function updateProgress() {
  const t = currentTemplate();
  const done = t.items.filter((i) => checks[i.key]).length;
  const pct = t.items.length ? Math.round((done / t.items.length) * 100) : 0;
  $('progressBar').style.setProperty('--value', pct + '%');
  $('progressLabel').textContent = done + ' of ' + t.items.length + ' ready (' + pct + '%)';
}

function renderApplicability() {
  const planType = ($('planType').value || 'unknown').trim().toLowerCase();
  const serviceDate = $('serviceDate').value || '';
  const box = $('applicabilityRows');
  box.innerHTML = '';
  for (const st of STATUTES) {
    const r = evaluateStatute(st, planType, serviceDate);
    const div = document.createElement('div');
    div.className = 'statute-row';
    div.style.padding = '8px 0';
    div.innerHTML =
      '<div><strong>' + st.name + '</strong> <span class="state-pill state-' + r.state + '">' + r.state + '</span></div>' +
      '<div class="ag-caption ag-muted">' + st.topic + '</div>' +
      '<div class="ag-body-s">' + r.reason + '</div>';
    box.appendChild(div);
  }
}

function renderDeadline() {
  const denialDate = $('denialDate').value;
  const body = $('deadlineBody');
  if (!denialDate) { body.textContent = 'Enter the adverse determination date.'; body.className = 'ag-body-s ag-muted'; return; }
  const start = new Date(denialDate + 'T00:00:00');
  const deadline = new Date(start.getTime());
  deadline.setMonth(deadline.getMonth() + 4); // 4 months, per 40 P.S. 991.2164e
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const days = Math.ceil((deadline - today) / 86400000);
  const iso = deadline.toISOString().slice(0, 10);
  let cls = 'deadline-ok';
  let note = 'External review may be requested within 4 months of the final adverse benefit determination.';
  if (days < 0) { cls = 'deadline-urgent'; note = 'The 4-month external review window appears closed. Check expedited or good-cause exceptions.'; }
  else if (days <= 30) { cls = 'deadline-urgent'; note = 'Less than 30 days left in the external review window.'; }
  else if (days <= 90) { cls = 'deadline-warn'; note = 'Plan the filing soon: some steps must happen before the deadline.'; }
  body.className = 'ag-body-s ' + cls;
  body.textContent = 'Deadline ' + iso + ' · ' + (days >= 0 ? days + ' day(s) remaining. ' : 'expired. ') + note;
}

function loadSaved() { saved = AG.storage.get('cases', []); }
function persistSaved() { AG.storage.set('cases', saved); }

function renderSaved() {
  const box = $('savedList');
  box.innerHTML = '';
  if (!saved.length) {
    box.innerHTML = '<div class="ag-empty"><div class="ag-empty-icon">≡</div><div class="ag-empty-title">No saved cases</div><p>Prepare a case and tap Save case.</p></div>';
    return;
  }
  for (const c of saved) {
    const t = TEMPLATES.find((x) => x.id === c.templateId) || TEMPLATES[0];
    const done = t.items.filter((i) => c.checks[i.key]).length;
    const card = document.createElement('section');
    card.className = 'ag-card ag-card-outlined saved-item';
    card.innerHTML =
      '<div class="ag-card-title">' + t.label + ' · ' + (c.planType || 'unknown') + '</div>' +
      '<div class="saved-meta">' + c.at + ' · ' + done + '/' + t.items.length + ' items · service ' + (c.serviceDate || '?') + '</div>';
    const actions = document.createElement('div');
    actions.className = 'ag-card-actions';
    const open = document.createElement('button');
    open.className = 'ag-btn ag-btn-text';
    open.textContent = 'Open';
    open.onclick = () => {
      templateId = c.templateId; checks = { ...c.checks };
      $('planType').value = c.planType || '';
      $('serviceDate').value = c.serviceDate || '';
      $('denialDate').value = c.denialDate || '';
      showTab('plan'); renderChips(); renderChecklist(); renderApplicability(); renderDeadline();
    };
    const del = document.createElement('button');
    del.className = 'ag-btn ag-btn-text';
    del.textContent = 'Delete';
    del.onclick = () => {
      saved = saved.filter((x) => x.id !== c.id);
      persistSaved(); renderSaved();
    };
    actions.append(open, del);
    card.appendChild(actions);
    box.appendChild(card);
  }
}

const VIEWS = ['plan', 'saved'];
function showTab(tab) {
  for (const v of VIEWS) $('view-' + v).classList.toggle('hidden', v !== tab);
  document.querySelectorAll('.ag-navbar-item').forEach((el) => el.classList.toggle('is-active', el.dataset.tab === tab));
  if (tab === 'saved') renderSaved();
}

$('navbar').addEventListener('click', (e) => {
  const item = e.target.closest('.ag-navbar-item');
  if (item) showTab(item.dataset.tab);
});

$('saveBtn').addEventListener('click', () => {
  const t = currentTemplate();
  const done = t.items.filter((i) => checks[i.key]).length;
  if (!done) { AG.ui.toast('Check at least one item first'); return; }
  saved.unshift({
    id: 'k' + Date.now(), at: new Date().toLocaleString(), templateId,
    checks: { ...checks }, planType: $('planType').value, serviceDate: $('serviceDate').value, denialDate: $('denialDate').value,
  });
  persistSaved();
  AG.ui.toast('Case saved');
  AG.device.haptic('success');
});

$('resetBtn').addEventListener('click', async () => {
  const ok = await AG.ui.confirm({ title: 'Reset this case?', message: 'Checklist and context are cleared.', ok: 'Reset', destructive: true });
  if (!ok) return;
  checks = {};
  $('planType').value = ''; $('serviceDate').value = ''; $('denialDate').value = '';
  renderChecklist(); renderApplicability(); renderDeadline();
});

$('shareBtn').addEventListener('click', () => {
  const t = currentTemplate();
  const lines = ['Appeal Ready - ' + t.label, t.sub, 'Plan: ' + ($('planType').value || 'unknown'), 'Service date: ' + ($('serviceDate').value || '?'), 'Denial date: ' + ($('denialDate').value || '?'), ''];
  for (const item of t.items) lines.push((checks[item.key] ? '[x] ' : '[ ] ') + item.label);
  AG.device.share({ title: 'Appeal checklist', text: lines.join('\n') });
});

$('planType').addEventListener('input', renderApplicability);
$('serviceDate').addEventListener('change', renderApplicability);
$('denialDate').addEventListener('change', renderDeadline);

AntiGem.onBack(() => {
  const active = document.querySelector('.ag-navbar-item.is-active');
  if (active && active.dataset.tab !== 'plan') { showTab('plan'); return true; }
  return false;
});

loadSaved();
renderChips();
renderChecklist();
renderApplicability();
renderDeadline();

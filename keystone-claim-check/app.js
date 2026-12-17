const AG = window.AntiGem;
const $ = (id) => document.getElementById(id);

// ---------- statute model (Contrarian Angle: conditional applicability) ----------
const PLAN_TYPES = ['commercial', 'pennie', 'erisa', 'medicare', 'medicaid', 'unknown'];

const STATUTES = [
  {
    key: 'act52',
    name: 'Act 52 of 2025 (SB 88)',
    topic: 'Diagnostic breast imaging cost-sharing',
    start: '2025-06-13',
    end: '2035-12-31',
    applicable: ['commercial', 'pennie'],
    excluded: ['erisa', 'medicare', 'medicaid'],
  },
  {
    key: 'act85',
    name: 'Act 85 of 2026 (HB 2464)',
    topic: 'SUD / behavioral health parity',
    start: '2026-12-21',
    end: '2035-12-31',
    applicable: ['commercial', 'pennie'],
    excluded: ['erisa', 'medicare', 'medicaid'],
  },
];

// Returns {state: 'applicable'|'inapplicable'|'inconclusive', reason}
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

// ---------- money helpers (integer cents, no float math) ----------
function toCents(value) {
  if (value === null || value === undefined || String(value).trim() === '') return null;
  const cleaned = String(value).replace(/[$, ]/g, '');
  if (!/^\d+(\.\d{0,2})?$/.test(cleaned)) return NaN;
  const [dollars, frac = ''] = cleaned.split('.');
  return Number(dollars) * 100 + Number((frac + '00').slice(0, 2));
}
function fmt(cents) {
  if (cents === null || Number.isNaN(cents)) return '—';
  const sign = cents < 0 ? '-' : '';
  const abs = Math.abs(cents);
  return sign + '$' + Math.floor(abs / 100) + '.' + String(abs % 100).padStart(2, '0');
}

// ---------- claim checks ----------
function checkClaim(c) {
  const findings = [];
  const add = (code, severity, message) => findings.push({ code, severity, message });

  const billed = toCents(c.billed), allowed = toCents(c.allowed), paid = toCents(c.paid), share = toCents(c.share);
  const anyAmount = [billed, allowed, paid, share].some((v) => v !== null);
  if (!anyAmount) {
    add('INPUT-EMPTY', 'warn', 'Enter at least the billed, allowed, paid and patient share amounts.');
    return { findings, expectedShare: null, variance: null };
  }
  for (const [label, v] of [['billed', billed], ['allowed', allowed], ['paid', paid], ['patient share', share]]) {
    if (Number.isNaN(v)) add('FIN-NEGATIVE-INPUT', 'error', 'The ' + label + ' amount is not a valid dollar value.');
  }

  // financial invariant: paid <= allowed <= billed
  if (allowed !== null && billed !== null && !Number.isNaN(allowed) && !Number.isNaN(billed) && allowed > billed) {
    add('FIN-INVARIANT', 'error', 'Allowed (' + fmt(allowed) + ') exceeds billed (' + fmt(billed) + ').');
  }
  if (paid !== null && allowed !== null && !Number.isNaN(paid) && !Number.isNaN(allowed) && paid > allowed) {
    add('FIN-INVARIANT', 'error', 'Paid (' + fmt(paid) + ') exceeds allowed (' + fmt(allowed) + ').');
  }

  // zero-payment limbo
  if (allowed !== null && paid !== null && allowed > 0 && paid === 0 && !c.denialCode) {
    add('ING-ZERO-PAYMENT', 'warn', 'Allowed is ' + fmt(allowed) + ' but the plan paid $0.00 with no denial code.');
  }

  // cost-share variance
  let expectedShare = null, variance = null;
  if (allowed !== null && paid !== null && share !== null &&
      ![allowed, paid, share].some(Number.isNaN)) {
    expectedShare = allowed - paid;
    variance = share - expectedShare;
    if (variance > 0) {
      add('COST-SHARE-VARIANCE', 'error', 'Patient share ' + fmt(share) + ' exceeds expected in-network share ' + fmt(expectedShare) + ' by ' + fmt(variance) + '.');
    } else if (variance < 0) {
      add('COST-SHARE-UNDER', 'info', 'Patient share ' + fmt(share) + ' is below expected share ' + fmt(expectedShare) + ' (credit ' + fmt(-variance) + ').');
    } else {
      add('COST-SHARE-MATCH', 'ok', 'Patient share matches expected in-network share (' + fmt(expectedShare) + ').');
    }
  }

  // mandate checks (conditional applicability)
  const planType = (c.planType || 'unknown').trim().toLowerCase();
  const serviceDate = c.serviceDate || '';
  const category = c.category || 'other';

  if (category === 'breast') {
    const st = STATUTES[0];
    const r = evaluateStatute(st, planType, serviceDate);
    if (r.state === 'applicable' && share !== null && !Number.isNaN(share) && share > 0) {
      add('MANDATE-$0', 'error', st.name + ': covered diagnostic breast imaging should have $0 patient share; found ' + fmt(share) + '.');
    } else if (r.state === 'applicable') {
      add('MANDATE-$0', 'ok', st.name + ': applicable and patient share is $0.');
    } else {
      add('STATUTE-' + r.state.toUpperCase(), 'info', st.name + ': ' + r.state + ' (' + r.reason + ').');
    }
  }

  if (category === 'sud') {
    const st = STATUTES[1];
    const r = evaluateStatute(st, planType, serviceDate);
    add('STATUTE-' + r.state.toUpperCase(), r.state === 'applicable' ? 'info' : 'info',
      st.name + ': ' + r.state + ' (' + r.reason + ').');
  }

  if (category === 'other' && serviceDate) {
    for (const st of STATUTES) {
      const r = evaluateStatute(st, planType, serviceDate);
      if (r.state === 'inconclusive') {
        add('PLAN-VERIFY', 'info', 'Plan type is unclear for ' + st.name + '; verify the plan regulatory type before relying on a mandate.');
        break;
      }
    }
  }

  return { findings, expectedShare, variance };
}

// ---------- persistence ----------
const KEY = 'claims';
function loadClaims() { return AG.storage.get(KEY, []); }
function saveClaims(list) { AG.storage.set(KEY, list); }

function claimSummary(entry) {
  const c = entry.claim;
  const lines = [
    'Keystone Claim Check - ' + entry.at,
    'Billed ' + (c.billed || '?') + ' | Allowed ' + (c.allowed || '?') + ' | Paid ' + (c.paid || '?') + ' | Patient share ' + (c.share || '?'),
    'Plan: ' + (c.planType || 'unknown') + ' | Service date: ' + (c.serviceDate || '?') + ' | Category: ' + (c.category || 'other'),
  ];
  for (const f of entry.findings) lines.push('[' + f.severity.toUpperCase() + '] ' + f.code + ': ' + f.message);
  return lines.join('\n');
}

// ---------- rendering ----------
function renderResult(claim, outcome) {
  const box = $('results');
  box.innerHTML = '';
  if (outcome.expectedShare !== null) {
    const card = document.createElement('section');
    card.className = 'ag-card ag-card-elevated';
    card.innerHTML =
      '<div class="summary-row"><span>Expected in-network share</span><span class="mono">' + fmt(outcome.expectedShare) + '</span></div>' +
      '<div class="summary-row"><span>Variance</span><span class="mono">' + fmt(outcome.variance) + '</span></div>';
    box.appendChild(card);
  }
  for (const f of outcome.findings) {
    const div = document.createElement('div');
    div.className = 'finding ' + f.severity;
    const code = document.createElement('div');
    code.className = 'code';
    code.textContent = f.code + ' · ' + f.severity.toUpperCase();
    const msg = document.createElement('div');
    msg.className = 'msg';
    msg.textContent = f.message;
    div.append(code, msg);
    box.appendChild(div);
  }
  AG.device.haptic(outcome.findings.some((f) => f.severity === 'error') ? 'warning' : 'success');
}

function renderHistory() {
  const list = loadClaims();
  const box = $('historyList');
  box.innerHTML = '';
  if (!list.length) {
    box.innerHTML = '<div class="ag-empty"><div class="ag-empty-icon">≡</div><div class="ag-empty-title">No saved claims</div><p>Run a check and save it to keep a local audit trail.</p></div>';
    return;
  }
  for (const entry of list) {
    const card = document.createElement('section');
    card.className = 'ag-card ag-card-outlined history-item';
    const errors = entry.findings.filter((f) => f.severity === 'error').length;
    const warns = entry.findings.filter((f) => f.severity === 'warn').length;
    card.innerHTML =
      '<div class="ag-card-title">' + (entry.claim.planType || 'unknown') + ' · ' + (entry.claim.serviceDate || 'no date') + '</div>' +
      '<div class="history-meta">' + entry.at + ' · ' + errors + ' error(s), ' + warns + ' warning(s)</div>' +
      '<div class="ag-card-sub mono">Allowed ' + (entry.claim.allowed || '?') + ' · Share ' + (entry.claim.share || '?') + '</div>';
    const actions = document.createElement('div');
    actions.className = 'ag-card-actions';
    const del = document.createElement('button');
    del.className = 'ag-btn ag-btn-text';
    del.textContent = 'Delete';
    del.onclick = () => {
      const next = loadClaims().filter((e) => e.id !== entry.id);
      saveClaims(next);
      renderHistory();
    };
    const shareOne = document.createElement('button');
    shareOne.className = 'ag-btn ag-btn-text';
    shareOne.textContent = 'Share';
    shareOne.onclick = () => AG.device.share({ title: 'Claim audit', text: claimSummary(entry) });
    actions.append(shareOne, del);
    card.appendChild(actions);
    box.appendChild(card);
  }
}

function renderStatuteTable() {
  const box = $('statuteTable');
  const planType = ($('planType').value || 'unknown').trim().toLowerCase();
  const serviceDate = $('serviceDate').value || '';
  box.innerHTML = '';
  for (const st of STATUTES) {
    const r = evaluateStatute(st, planType, serviceDate);
    const row = document.createElement('div');
    row.className = 'statute-row';
    row.innerHTML =
      '<div><strong>' + st.name + '</strong> <span class="state-pill state-' + r.state + '">' + r.state + '</span></div>' +
      '<div class="ag-caption ag-muted">' + st.topic + ' · window ' + st.start + ' to ' + st.end + '</div>' +
      '<div class="ag-body-s">' + r.reason + '</div>';
    box.appendChild(row);
  }
}

// ---------- tabs ----------
const VIEWS = ['check', 'history', 'about'];
function showTab(tab) {
  for (const v of VIEWS) $('view-' + v).classList.toggle('hidden', v !== tab);
  document.querySelectorAll('.ag-navbar-item').forEach((el) => {
    el.classList.toggle('is-active', el.dataset.tab === tab);
  });
  if (tab === 'history') renderHistory();
  if (tab === 'about') renderStatuteTable();
}

// ---------- events ----------
document.getElementById('navbar').addEventListener('click', (e) => {
  const item = e.target.closest('.ag-navbar-item');
  if (item) showTab(item.dataset.tab);
});

$('checkBtn').addEventListener('click', () => {
  const claim = {
    billed: $('billed').value, allowed: $('allowed').value, paid: $('paid').value,
    share: $('share').value, planType: $('planType').value, serviceDate: $('serviceDate').value,
    category: $('category').value || 'other', denialCode: $('denialCode').value,
  };
  const outcome = checkClaim(claim);
  renderResult(claim, outcome);
  const entry = { id: 'c' + Date.now(), at: new Date().toLocaleString(), claim, findings: outcome.findings };
  const list = loadClaims();
  list.unshift(entry);
  saveClaims(list.slice(0, 50));
  AG.ui.toast('Check saved to history');
});

$('clearBtn').addEventListener('click', () => {
  for (const id of ['billed', 'allowed', 'paid', 'share', 'planType', 'serviceDate', 'category', 'denialCode']) $(id).value = '';
  $('results').innerHTML = '';
});

$('shareBtn').addEventListener('click', () => {
  const list = loadClaims();
  if (!list.length) { AG.ui.toast('Nothing to share yet'); return; }
  AG.device.share({ title: 'Keystone Claim Check summary', text: list.slice(0, 5).map(claimSummary).join('\n\n---\n\n') });
});

// keep plan type / date changes in the About tab table fresh
$('planType').addEventListener('input', renderStatuteTable);
$('serviceDate').addEventListener('change', renderStatuteTable);

AntiGem.onBack(() => {
  const active = document.querySelector('.ag-navbar-item.is-active');
  if (active && active.dataset.tab !== 'check') { showTab('check'); return true; }
  return false;
});

showTab('check');

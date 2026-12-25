const AG = window.AntiGem;
const $ = (id) => document.getElementById(id);

const MAX_FILE_BYTES = 2 * 1024 * 1024; // hashing / preview cap per file
const MAX_PREVIEW_LINES = 200;
const IMPORTS_DIR = 'data/imports';
const MANIFEST_KEY = 'manifest';
const RESULTS_KEY = 'lastResults';

// ---------------------------------------------------------------------------
// SHA-256 (FIPS 180-4), pure JS so it is deterministic and offline.
// ---------------------------------------------------------------------------
const K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

function rotr(x, n) {
  return (x >>> n) | (x << (32 - n));
}

export function sha256Hex(bytes) {
  const h = new Uint32Array([
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
  ]);
  const len = bytes.length;
  const paddedLen = ((len + 9 + 63) >> 6) << 6;
  const padded = new Uint8Array(paddedLen);
  padded.set(bytes);
  padded[len] = 0x80;
  const dv = new DataView(padded.buffer);
  dv.setUint32(paddedLen - 8, Math.floor((len * 8) / 0x100000000));
  dv.setUint32(paddedLen - 4, (len * 8) >>> 0);

  const w = new Uint32Array(64);
  for (let off = 0; off < paddedLen; off += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getUint32(off + i * 4);
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let [a, b, c, d, e, f, g, hh] = h;
    for (let i = 0; i < 64; i++) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const t1 = (hh + S1 + ch + K[i] + w[i]) >>> 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const t2 = (S0 + maj) >>> 0;
      hh = g; g = f; f = e; e = (d + t1) >>> 0;
      d = c; c = b; b = a; a = (t1 + t2) >>> 0;
    }
    h[0] = (h[0] + a) >>> 0; h[1] = (h[1] + b) >>> 0;
    h[2] = (h[2] + c) >>> 0; h[3] = (h[3] + d) >>> 0;
    h[4] = (h[4] + e) >>> 0; h[5] = (h[5] + f) >>> 0;
    h[6] = (h[6] + g) >>> 0; h[7] = (h[7] + hh) >>> 0;
  }
  let out = '';
  for (const x of h) out += x.toString(16).padStart(8, '0');
  return out;
}

function base64ToBytes(b64) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}

// ---------------------------------------------------------------------------
// Manifest parsing: reject path traversal and absolute paths.
// ---------------------------------------------------------------------------
export function normalizeRelativePath(raw) {
  let s = String(raw).trim().replace(/\\/g, '/');
  while (s.startsWith('./')) s = s.slice(2);
  if (!s) return null;
  if (s.startsWith('/') || s.startsWith('~') || /^[A-Za-z]:/.test(s)) return null;
  const parts = s.split('/');
  if (parts.some((p) => p === '..' || p === '' || p === '.')) return null;
  return parts.join('/');
}

export function parseManifest(text) {
  const entries = [];
  const rejected = [];
  for (const raw of String(text).split('\n')) {
    const line = raw.replace(/\r$/, '');
    if (!line.trim()) continue;
    const m = line.match(/^([0-9a-fA-F]{64}) [ *](.+)$/);
    if (!m) {
      rejected.push({ path: line.slice(0, 120), reason: 'malformed line' });
      continue;
    }
    const norm = normalizeRelativePath(m[2]);
    if (!norm) {
      rejected.push({ path: m[2].slice(0, 120), reason: 'unsafe path (absolute, ~ or contains ..)' });
      continue;
    }
    entries.push({ hash: m[1].toLowerCase(), path: norm });
  }
  return { entries, rejected };
}

// ---------------------------------------------------------------------------
// Files
// ---------------------------------------------------------------------------
async function ensureImportsDir() {
  if (!(await AG.fs.exists(IMPORTS_DIR))) await AG.fs.mkdir(IMPORTS_DIR);
}

async function listArtifacts() {
  await ensureImportsDir();
  const listed = await AG.fs.list(IMPORTS_DIR);
  return listed.filter((f) => f.type === 'file');
}

async function readFileBytes(path) {
  const b64 = await AG.fs.read(path, { encoding: 'base64' });
  return base64ToBytes(b64);
}

// ---------------------------------------------------------------------------
// Verification
// ---------------------------------------------------------------------------
async function verifyAll() {
  const manifest = AG.storage.get(MANIFEST_KEY, null);
  if (!manifest || !manifest.entries.length) {
    AG.ui.toast('Import a manifest first');
    return;
  }
  const files = await listArtifacts();
  const byName = new Map(files.map((f) => [f.name, f]));
  const results = [];

  for (const entry of manifest.entries) {
    const base = entry.path.split('/').pop();
    const file = byName.get(entry.path) || byName.get(base);
    if (!file) {
      results.push({ path: entry.path, status: 'MISSING', expected: entry.hash });
      continue;
    }
    if (file.size > MAX_FILE_BYTES) {
      results.push({ path: entry.path, file: file.name, status: 'SKIPPED', reason: 'file exceeds 2 MB cap' });
      continue;
    }
    const actual = sha256Hex(await readFileBytes(file.path));
    results.push({
      path: entry.path,
      file: file.name,
      expected: entry.hash,
      actual,
      status: actual === entry.hash ? 'PASS' : 'MISMATCH',
    });
  }

  const referenced = new Set(results.map((r) => r.file).filter(Boolean));
  for (const f of files) {
    if (!referenced.has(f.name)) results.push({ path: f.name, status: 'EXTRA', reason: 'not listed in manifest' });
  }
  for (const r of manifest.rejected) results.push({ path: r.path, status: 'REJECTED', reason: r.reason });

  results.sort((a, b) => a.path.localeCompare(b.path));
  const summary = {};
  for (const r of results) summary[r.status] = (summary[r.status] || 0) + 1;
  const payload = { at: new Date().toLocaleString(), results, summary };
  AG.storage.set(RESULTS_KEY, payload);
  renderResults();
  AG.device.haptic(summary.MISMATCH || summary.MISSING ? 'warning' : 'success');
}

// ---------------------------------------------------------------------------
// Preview (bounded)
// ---------------------------------------------------------------------------
async function openPreview(name) {
  const path = IMPORTS_DIR + '/' + name;
  const info = await AG.fs.stat(path);
  if (!info) { AG.ui.toast('File not found'); return; }
  if (info.size > MAX_FILE_BYTES) {
    AG.ui.toast('File is larger than the 2 MB preview cap');
    return;
  }
  // Invalid UTF-8 decodes with replacement characters instead of throwing.
  const text = await AG.fs.read(path, { encoding: 'utf8' });
  const lines = text.split('\n');
  const shown = lines.slice(0, MAX_PREVIEW_LINES).join('\n');
  const truncated = lines.length > MAX_PREVIEW_LINES;
  $('previewTitle').textContent = name + ' (' + info.size + ' bytes' + (truncated ? ', first ' + MAX_PREVIEW_LINES + ' lines' : '') + ')';
  $('previewBody').textContent = shown;
  $('previewCard').classList.remove('hidden');
  $('previewCard').scrollIntoView({ behavior: 'smooth' });
}

// ---------------------------------------------------------------------------
// Rendering
// ---------------------------------------------------------------------------
const BADGE_CLASS = {
  PASS: 'ag-badge-success',
  MISMATCH: 'ag-badge',
  MISSING: 'ag-badge-warning',
  EXTRA: 'ag-badge-neutral',
  SKIPPED: 'ag-badge-neutral',
  REJECTED: 'ag-badge',
};

function renderManifestCard() {
  const manifest = AG.storage.get(MANIFEST_KEY, null);
  const sub = $('manifestSub');
  if (!manifest) {
    sub.textContent = 'No MANIFEST.sha256 imported.';
    $('verifyBtn').disabled = true;
    return;
  }
  sub.textContent =
    manifest.name + ' · ' + manifest.entries.length + ' entries' +
    (manifest.rejected.length ? ' · ' + manifest.rejected.length + ' rejected' : '') +
    ' · imported ' + manifest.at;
  $('verifyBtn').disabled = manifest.entries.length === 0;
}

async function renderArtifactsCard() {
  const files = await listArtifacts();
  $('artifactsSub').textContent = files.length
    ? files.length + ' artifact(s): ' + files.map((f) => f.name).join(', ')
    : 'No artifacts imported.';
}

function renderResults() {
  const payload = AG.storage.get(RESULTS_KEY, null);
  const list = $('entryList');
  list.innerHTML = '';
  const summaryCard = $('summaryCard');
  if (!payload) { summaryCard.classList.add('hidden'); return; }

  const entries = Object.entries(payload.summary).sort();
  summaryCard.className = 'ag-card ag-card-elevated';
  summaryCard.innerHTML =
    '<div class="ag-card-title">Last verification</div>' +
    '<div class="ag-card-sub">' + payload.at + '</div>' +
    '<div class="summary-grid">' +
    entries.map(([k, v]) => '<span class="ag-badge ' + (BADGE_CLASS[k] || 'ag-badge-neutral') + '">' + k + ': ' + v + '</span>').join('') +
    '</div>';

  for (const r of payload.results) {
    const card = document.createElement('section');
    card.className = 'ag-card ag-card-outlined entry';
    const badgeClass = BADGE_CLASS[r.status] || 'ag-badge-neutral';
    card.innerHTML =
      '<div class="entry-head">' +
        '<span class="entry-path"></span>' +
        '<span class="ag-badge ' + badgeClass + '"></span>' +
      '</div>' +
      '<div class="entry-meta"></div>';
    card.querySelector('.entry-path').textContent = r.path;
    card.querySelector('.ag-badge').textContent = r.status;
    const meta = card.querySelector('.entry-meta');
    if (r.status === 'PASS' || r.status === 'MISMATCH') {
      meta.textContent = 'expected ' + r.expected + ' · actual ' + r.actual;
    } else if (r.status === 'MISSING') {
      meta.textContent = 'expected ' + r.expected + ' · file not imported';
    } else {
      meta.textContent = r.reason || '';
    }
    if (r.file) {
      const btn = document.createElement('button');
      btn.className = 'ag-btn ag-btn-text';
      btn.textContent = 'Preview';
      btn.onclick = () => openPreview(r.file);
      card.appendChild(btn);
    }
    list.appendChild(card);
  }
}

// ---------------------------------------------------------------------------
// Actions
// ---------------------------------------------------------------------------
$('importArtifactsBtn').addEventListener('click', async () => {
  try {
    const picked = await AG.fs.pick({ multiple: true });
    if (picked.length) {
      AG.ui.toast(picked.length + ' artifact(s) imported');
      AG.device.haptic('success');
      await renderArtifactsCard();
    }
  } catch (e) {
    AG.ui.toast('Import failed: ' + (e && e.message ? e.message : e));
  }
});

$('importManifestBtn').addEventListener('click', async () => {
  try {
    const picked = await AG.fs.pick({ multiple: false });
    if (!picked.length) return;
    const file = picked[0];
    const text = await AG.fs.read(file.path, { encoding: 'utf8' });
    const parsed = parseManifest(text);
    AG.storage.set(MANIFEST_KEY, {
      name: file.name,
      at: new Date().toLocaleString(),
      entries: parsed.entries,
      rejected: parsed.rejected,
    });
    if (parsed.rejected.length) {
      AG.ui.toast(parsed.rejected.length + ' unsafe/malformed manifest line(s) rejected');
    } else {
      AG.ui.toast(parsed.entries.length + ' manifest entries loaded');
    }
    renderManifestCard();
  } catch (e) {
    AG.ui.toast('Manifest import failed: ' + (e && e.message ? e.message : e));
  }
});

$('verifyBtn').addEventListener('click', () => {
  verifyAll().catch((e) => AG.ui.toast('Verify failed: ' + (e && e.message ? e.message : e)));
});

$('clearBtn').addEventListener('click', async () => {
  const ok = await AG.ui.confirm({
    title: 'Clear imported data?',
    message: 'Imported artifacts, the manifest and results are deleted.',
    ok: 'Clear',
    destructive: true,
  });
  if (!ok) return;
  try {
    if (await AG.fs.exists(IMPORTS_DIR)) await AG.fs.delete(IMPORTS_DIR, { recursive: true });
    AG.storage.remove(MANIFEST_KEY);
    AG.storage.remove(RESULTS_KEY);
    $('entryList').innerHTML = '';
    $('summaryCard').classList.add('hidden');
    $('previewCard').classList.add('hidden');
    renderManifestCard();
    await renderArtifactsCard();
    AG.ui.toast('Cleared');
  } catch (e) {
    AG.ui.toast('Clear failed: ' + (e && e.message ? e.message : e));
  }
});

$('previewClose').addEventListener('click', () => $('previewCard').classList.add('hidden'));

AntiGem.onBack(() => {
  if (!$('previewCard').classList.contains('hidden')) {
    $('previewCard').classList.add('hidden');
    return true;
  }
  return false;
});

// ---------------------------------------------------------------------------
// Init
// ---------------------------------------------------------------------------
// Pure helpers exposed for the on-device test harness (miniapp_eval).
window.__keystoneTest = { sha256Hex, parseManifest, normalizeRelativePath };

(async () => {
  await ensureImportsDir();
  renderManifestCard();
  await renderArtifactsCard();
  renderResults();
})();

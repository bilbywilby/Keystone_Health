const AG = window.AntiGem;
const $ = (id) => document.getElementById(id);

const IMPORTS_DIR = 'data/imports';
const INDEX_KEY = 'fileIndex';
const MAX_PREVIEW_BYTES = 2 * 1024 * 1024;
const MAX_RECORDS = 200;
const MAX_TABLES = 32;
const MAX_ROWS = 100;

// --- SHA-256 (same tested implementation as the Export Viewer) ---------------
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

function sha256Hex(bytes) {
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

// --- file index -------------------------------------------------------------
function loadIndex() { return AG.storage.get(INDEX_KEY, []); }
function saveIndex(list) { AG.storage.set(INDEX_KEY, list); }

async function readIndexedFiles() {
  const index = loadIndex();
  const out = [];
  for (const entry of index) {
    const info = await AG.fs.stat(IMPORTS_DIR + '/' + entry.name);
    if (!info) continue;
    out.push({ ...entry, size: info.size });
  }
  return out;
}

function kindOf(name) {
  const lower = name.toLowerCase();
  if (lower.endsWith('.jsonl')) return 'AUDIT JSONL';
  if (lower.endsWith('.html') || lower.endsWith('.htm')) return 'RATE HTML';
  if (lower.endsWith('.sha256') || lower === 'manifest.sha256') return 'MANIFEST';
  return 'FILE';
}

// --- inspection -------------------------------------------------------------
async function inspectFile(entry) {
  const path = IMPORTS_DIR + '/' + entry.name;
  const bytes = base64ToBytes(await AG.fs.read(path, { encoding: 'base64' }));
  const digest = sha256Hex(bytes);
  const kind = kindOf(entry.name);

  const body = $('detailBody');
  body.innerHTML = '';
  $('detailTitle').textContent = entry.name;
  $('detailMeta').textContent = kind + ' · ' + bytes.length + ' bytes · sha256 ' + digest;

  if (bytes.length > MAX_PREVIEW_BYTES) {
    body.innerHTML = '<div class="ag-empty"><div class="ag-empty-title">File too large to preview</div><p>The 2 MB preview cap applies; the hash above covers the whole file.</p></div>';
    return;
  }

  let text;
  try {
    text = new TextDecoder('utf-8', { fatal: false }).decode(bytes);
  } catch (e) {
    text = '';
    body.textContent = 'Could not decode as UTF-8.';
  }

  if (kind === 'AUDIT JSONL') {
    renderJsonl(text, body);
  } else if (kind === 'RATE HTML') {
    renderHtmlTables(text, body);
  } else if (kind === 'MANIFEST') {
    renderManifest(text, body, digest);
  } else {
    renderText(text, body);
  }
}

function renderJsonl(text, body) {
  const filter = $('search').value.trim().toLowerCase();
  let shown = 0;
  let total = 0;
  const bad = [];
  for (const raw of text.split('\n')) {
    const line = raw.trim();
    if (!line) continue;
    total += 1;
    let record;
    try {
      record = JSON.parse(line);
    } catch (e) {
      bad.push(total);
      continue;
    }
    if (record === null || typeof record !== 'object' || Array.isArray(record)) {
      bad.push(total);
      continue;
    }
    const summary = Object.keys(record).sort().map((k) => {
      const v = record[k];
      return k + '=' + (v === null ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v));
    }).join(' | ');
    if (filter && !summary.toLowerCase().includes(filter)) continue;
    if (shown >= MAX_RECORDS) continue;
    shown += 1;
    const status = String(record.status || record.result || '').toUpperCase();
    const badge = document.createElement('span');
    badge.className = 'ag-badge ' + (/FLAG|FAIL|ERROR|DENIED/.test(status) ? '' : /PASS|OK|MATCH|VERIFIED/.test(status) ? 'ag-badge-success' : 'ag-badge-neutral');
    badge.textContent = status || 'RECORD';
    const div = document.createElement('div');
    div.className = 'record';
    const v = document.createElement('div');
    v.className = 'v';
    v.textContent = summary;
    div.append(badge, v);
    body.appendChild(div);
  }
  if (bad.length) {
    const p = document.createElement('div');
    p.className = 'record';
    p.style.color = 'var(--ag-error)';
    p.textContent = 'Malformed lines: ' + bad.slice(0, 20).join(', ') + (bad.length > 20 ? '…' : '');
    body.appendChild(p);
  }
  if (!body.querySelector('.record')) {
    body.innerHTML = '<div class="ag-empty"><div class="ag-empty-title">No records</div><p>' + (filter ? 'Nothing matches the filter.' : 'No JSONL records found.') + '</p></div>';
  }
}

function renderHtmlTables(text, body) {
  let doc;
  try {
    doc = new DOMParser().parseFromString(text, 'text/html');
  } catch (e) {
    body.textContent = 'Could not parse HTML.';
    return;
  }
  const tables = [...doc.querySelectorAll('table')].slice(0, MAX_TABLES);
  if (!tables.length) {
    body.innerHTML = '<div class="ag-empty"><div class="ag-empty-title">No tables</div><p>This HTML has no &lt;table&gt; elements.</p></div>';
    return;
  }
  tables.forEach((table, index) => {
    const block = document.createElement('div');
    block.className = 'table-block';
    const title = document.createElement('div');
    title.className = 'ag-caption ag-muted';
    title.textContent = 'Table ' + index;
    block.appendChild(title);
    const rendered = document.createElement('table');
    const rows = [...table.querySelectorAll('tr')].slice(0, MAX_ROWS);
    rows.forEach((tr) => {
      const outRow = document.createElement('tr');
      for (const cell of tr.querySelectorAll('th,td')) {
        const el = document.createElement(cell.tagName.toLowerCase() === 'th' ? 'th' : 'td');
        el.textContent = cell.textContent.replace(/\s+/g, ' ').trim().slice(0, 200);
        outRow.appendChild(el);
      }
      if (outRow.children.length) rendered.appendChild(outRow);
    });
    block.appendChild(rendered);
    body.appendChild(block);
  });
}

function renderManifest(text, body, actualDigest) {
  const entries = [];
  for (const raw of text.split('\n')) {
    const line = raw.replace(/\r$/, '');
    if (!line.trim()) continue;
    const m = line.match(/^([0-9a-fA-F]{64}) [ *](.+)$/);
    if (!m) {
      entries.push({ path: line.slice(0, 80), expected: 'malformed', status: 'BAD' });
      continue;
    }
    const safe = !/^(\/|~)/.test(m[2]) && !m[2].split('/').includes('..');
    entries.push({ path: m[2], expected: m[1].toLowerCase(), status: safe ? 'OK-PATH' : 'UNSAFE' });
  }
  for (const e of entries.slice(0, MAX_RECORDS)) {
    const div = document.createElement('div');
    div.className = 'record';
    const badge = document.createElement('span');
    badge.className = 'ag-badge ' + (e.status === 'OK-PATH' ? 'ag-badge-neutral' : '');
    badge.textContent = e.status;
    const v = document.createElement('div');
    v.className = 'v';
    v.textContent = e.path + '  ' + e.expected.slice(0, 12) + '…';
    div.append(badge, v);
    body.appendChild(div);
  }
  const self = document.createElement('div');
  self.className = 'record';
  self.textContent = 'This file\u2019s own sha256: ' + actualDigest;
  body.appendChild(self);
}

function renderText(text, body) {
  const filter = $('search').value.trim().toLowerCase();
  const lines = text.split('\n');
  const pre = document.createElement('pre');
  pre.className = 'v';
  pre.textContent = lines
    .filter((l) => !filter || l.toLowerCase().includes(filter))
    .slice(0, MAX_RECORDS)
    .map((l) => l.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/g, '?'))
    .join('\n');
  body.appendChild(pre);
}

// --- list rendering ----------------------------------------------------------
async function renderFileList() {
  const files = await readIndexedFiles();
  $('filesSub').textContent = files.length ? files.length + ' file(s) imported' : 'No files imported.';
  const list = $('fileList');
  list.innerHTML = '';
  if (!files.length) {
    list.innerHTML = '<div class="ag-empty"><div class="ag-empty-icon">≡</div><div class="ag-empty-title">No packet files</div><p>Import audit JSONL, rate-filing HTML or a MANIFEST.sha256.</p></div>';
    return;
  }
  for (const entry of files) {
    const card = document.createElement('section');
    card.className = 'ag-card ag-card-outlined file-item';
    card.innerHTML =
      '<div class="file-head"><span class="file-name"></span><span class="ag-badge ag-badge-neutral"></span></div>' +
      '<div class="file-meta"></div>';
    card.querySelector('.file-name').textContent = entry.name;
    card.querySelector('.ag-badge').textContent = kindOf(entry.name);
    card.querySelector('.file-meta').textContent = entry.size + ' bytes';
    card.onclick = () => inspectFile(entry).then(() => $('detailCard').classList.remove('hidden')).catch((e) => AG.ui.toast('Inspect failed: ' + e.message));
    list.appendChild(card);
  }
}

// --- actions -----------------------------------------------------------------
$('importBtn').addEventListener('click', async () => {
  try {
    const picked = await AG.fs.pick({ multiple: true });
    if (!picked.length) return;
    const index = loadIndex();
    const known = new Set(index.map((e) => e.name));
    for (const file of picked) {
      if (!known.has(file.name)) index.push({ name: file.name, importedAt: Date.now() });
    }
    saveIndex(index);
    AG.device.haptic('success');
    AG.ui.toast(picked.length + ' file(s) imported');
    await renderFileList();
  } catch (e) {
    AG.ui.toast('Import failed: ' + e.message);
  }
});

$('search').addEventListener('input', () => {
  const title = $('detailTitle').textContent;
  if (!title) return;
  const entry = { name: title };
  inspectFile(entry).catch(() => {});
});

$('detailClose').addEventListener('click', () => $('detailCard').classList.add('hidden'));

$('clearBtn').addEventListener('click', async () => {
  const ok = await AG.ui.confirm({
    title: 'Clear packet files?',
    message: 'Imported files and the index are deleted.',
    ok: 'Clear',
    destructive: true,
  });
  if (!ok) return;
  try {
    if (await AG.fs.exists(IMPORTS_DIR)) await AG.fs.delete(IMPORTS_DIR, { recursive: true });
    AG.storage.remove(INDEX_KEY);
    $('detailCard').classList.add('hidden');
    await renderFileList();
    AG.ui.toast('Cleared');
  } catch (e) {
    AG.ui.toast('Clear failed: ' + e.message);
  }
});

AntiGem.onBack(() => {
  if (!$('detailCard').classList.contains('hidden')) {
    $('detailCard').classList.add('hidden');
    return true;
  }
  return false;
});

// Exposed for the on-device test harness.
window.__packetTest = { sha256Hex, kindOf };

(async () => {
  if (!(await AG.fs.exists(IMPORTS_DIR))) await AG.fs.mkdir(IMPORTS_DIR);
  await renderFileList();
})();

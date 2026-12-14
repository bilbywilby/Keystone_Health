# MD Notes

**A brand-new AntiGem mini app, delivered as one Markdown document.** (v1.1.0)

MD Notes is a small, offline Markdown notebook. Every note is a real `.md` file in the app's private folder, so notes stay plain text you can read, copy or share anywhere. It uses the AntiGem UI kit, follows the phone's light/dark theme automatically, and asks for **no permissions at all**.

What it does:

- **Notes as files**: each note is `data/notes/<stable-id>.md` whose first line is `# Title`. Ids are sanitized to `[a-z0-9_-]`, so a note can never escape its folder.
- **Search and tags**: type plain terms, `#tag` or `tag:tag`. Tag chips (with counts) filter the list, and the clear button resets everything. Tags are extracted from title and body while ignoring code blocks, inline code, links and bare URLs.
- **Editing**: autosave after 400 ms of idle typing (generation-guarded so an old write can't clobber a new one), an explicit Save button, and a flush whenever the app is hidden, paused or navigated back. Unsaved changes still ask before being discarded.
- **Workspace modes**: Auto (split on wide screens), Split, Edit and Preview, plus optional scroll sync between editor and preview. The choice is remembered between launches via `AntiGem.storage`.
- **Hardened preview**: code spans and validated links are tokenized first, all remaining text is HTML-escaped, and only absolute `http(s)`/`mailto` URLs are ever emitted as links. Links are re-verified on click and open in the system browser. A defensive CSP is set in `index.html`.
- **Backup, restore, export**: a versioned `md-notes-bundle` JSON envelope (2 MB / 250-note bounds, per-note validation), conflict handling (keep both, overwrite or skip), single-note `.md` export, and clipboard copy. Everything is written to `data/exports/` and copied to the clipboard.
- Native dialogs, toasts and haptics through `AntiGem.ui` / `AntiGem.device`; list titles, tags and messages are always rendered with `textContent`.

## Folder layout

```text
md-notes/
  manifest.json
  index.html
  style.css
  app.js
```

No build step, no dependencies, no network: the whole app is these four files.

## manifest.json

```json
{
  "manifest_version": 1,
  "id": "com.example.mdnotes",
  "name": "MD Notes",
  "version": "1.1.0",
  "description": "Markdown notes as real .md files: search, tags, preview, backup and share",
  "entry": "index.html",
  "theme_color": "#3949AB"
}
```

## index.html

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; media-src 'self' data: blob:; connect-src 'self'; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'none'">
  <title>MD Notes</title>
  <link rel="stylesheet" href="/_antigem/ui.css">
  <link rel="stylesheet" href="/style.css">
</head>
<body>

  <!-- Notes list -->
  <div class="ag-page" id="listView">
    <header class="ag-appbar">
      <h1 class="ag-appbar-title">MD Notes</h1>
      <div class="ag-appbar-actions">
        <button class="ag-btn ag-btn-icon" id="menuBtn" aria-label="More" title="More">⋮</button>
        <button class="ag-btn ag-btn-icon" id="newBtn" aria-label="New note" title="New note">＋</button>
      </div>
    </header>
    <main class="ag-content" id="listContent">
      <div class="status-banner" id="statusBanner" hidden role="status"></div>
      <div class="search-row">
        <label class="ag-field" id="searchField">
          <input class="ag-input" id="searchInput" type="search" placeholder=" " autocomplete="off">
          <span class="ag-label">Search notes or #tags</span>
        </label>
        <button class="ag-btn ag-btn-icon" id="clearSearch" aria-label="Clear search" title="Clear search" hidden>✕</button>
      </div>
      <div class="ag-chips" id="tagBar" hidden></div>
      <ul class="ag-list ag-divided" id="noteList"></ul>
      <div class="ag-empty" id="empty" hidden>
        <div class="ag-empty-icon" id="emptyIcon">📝</div>
        <div class="ag-empty-title" id="emptyTitle">No notes yet</div>
        <p class="ag-muted" id="emptyText">Tap ＋ to write your first Markdown note.</p>
        <button class="ag-btn ag-btn-tonal" id="resetFilter" hidden>Clear filters</button>
      </div>
    </main>
    <button class="ag-fab" id="fabNew" aria-label="New note">＋</button>
  </div>

  <!-- Editor -->
  <div class="ag-page" id="editorView" hidden>
    <header class="ag-appbar">
      <button class="ag-btn ag-btn-icon" id="backBtn" aria-label="Back">←</button>
      <h1 class="ag-appbar-title" id="editorTitle">Note</h1>
      <div class="ag-appbar-actions">
        <button class="ag-btn ag-btn-text" id="saveBtn">Save</button>
      </div>
    </header>
    <main class="ag-content">
      <label class="ag-field">
        <input class="ag-input" id="titleInput" placeholder=" " maxlength="120">
        <span class="ag-label">Title</span>
      </label>

      <div class="workspace-toolbar" role="toolbar" aria-label="Editor and preview modes">
        <button type="button" class="ag-btn ag-btn-sm mode-btn" data-mode="auto" aria-pressed="true">Auto</button>
        <button type="button" class="ag-btn ag-btn-sm mode-btn" data-mode="split" aria-pressed="false">Split</button>
        <button type="button" class="ag-btn ag-btn-sm mode-btn" data-mode="edit" aria-pressed="false">Edit</button>
        <button type="button" class="ag-btn ag-btn-sm mode-btn" data-mode="preview" aria-pressed="false">Preview</button>
        <label class="sync-scroll-toggle">
          <input id="syncScroll" type="checkbox" class="ag-checkbox" checked>
          <span>Sync scroll</span>
        </label>
      </div>

      <div class="editor-panes" id="panes">
        <label class="ag-field" id="bodyField">
          <textarea class="ag-textarea" id="bodyInput" placeholder=" " spellcheck="false"></textarea>
          <span class="ag-label">Markdown</span>
        </label>
        <article class="ag-card ag-card-outlined md-preview" id="preview" hidden></article>
      </div>

      <div class="ag-row editor-actions">
        <button class="ag-btn ag-btn-tonal" id="shareBtn">Share</button>
        <button class="ag-btn ag-btn-tonal" id="copyBtn">Copy</button>
        <button class="ag-btn ag-btn-tonal" id="exportBtn">Export</button>
        <span class="ag-grow"></span>
        <button class="ag-btn ag-btn-danger" id="deleteBtn">Delete</button>
      </div>
    </main>
  </div>

  <input type="file" id="importFile" accept=".json,.md,.markdown,application/json,text/markdown" hidden>

  <script src="/app.js"></script>
</body>
</html>
```

## style.css

```css
/* MD Notes - uses the AntiGem UI kit and theme variables (light + dark). */

[hidden] { display: none !important; }

.ag-appbar-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

#listContent { padding-bottom: 96px; } /* keep the last note above the FAB */

.meta {
  font-size: 12px;
  color: var(--ag-on-surface-variant);
  white-space: nowrap;
}

/* Status banner (textContent only, never innerHTML) */
.status-banner {
  margin: 0 0 12px;
  padding: 10px 12px;
  border-radius: 8px;
  font-size: 14px;
  background: var(--ag-surface-container-high);
  color: var(--ag-on-surface);
  border-left: 3px solid var(--ag-outline);
}
.status-banner.is-error { border-left-color: var(--ag-error); }
.status-banner.is-success { border-left-color: var(--ag-success); }

/* Search + tag filter */
.search-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.search-row .ag-field {
  flex: 1;
  min-width: 0;
  margin-bottom: 4px;
}
#tagBar {
  flex-wrap: wrap;
  gap: 8px;
  margin: 4px 0 14px;
}

/* Workspace mode toolbar */
.workspace-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin: 0 0 12px;
}
.mode-btn.is-active {
  font-weight: 600;
  outline: 2px solid var(--ag-primary);
  outline-offset: 1px;
}
.sync-scroll-toggle {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--ag-on-surface-variant);
}

/* Editor */
#bodyInput {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 14px;
  line-height: 1.55;
  min-height: 240px;
  resize: vertical;
}

.editor-actions { margin-top: 16px; }

/* Split view: editor and live preview side by side.
   minmax(0, 1fr) keeps long code lines from widening the grid. */
.editor-panes.split {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  align-items: start;
}
.editor-panes.split .ag-field { margin: 0; }
.editor-panes.split .md-preview {
  max-height: 60vh;
  overflow: auto;
}

/* Rendered Markdown */
.md-preview {
  min-height: 120px;
  padding: 16px;
  overflow-wrap: anywhere;
  line-height: 1.6;
}
.md-preview > :first-child { margin-top: 0; }
.md-preview > :last-child { margin-bottom: 0; }
.md-preview h1 { font-size: 1.5em; margin: 0.6em 0 0.4em; }
.md-preview h2 { font-size: 1.3em; margin: 0.7em 0 0.4em; }
.md-preview h3 { font-size: 1.15em; margin: 0.7em 0 0.3em; }
.md-preview pre {
  background: var(--ag-surface-container-low);
  border-radius: 8px;
  padding: 12px;
  overflow-x: auto;
}
.md-preview code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.9em;
  background: var(--ag-surface-container-low);
  border-radius: 4px;
  padding: 2px 5px;
}
.md-preview pre code { background: none; padding: 0; }
.md-preview blockquote {
  border-left: 3px solid var(--ag-primary);
  color: var(--ag-on-surface-variant);
  margin: 8px 0;
  padding: 2px 12px;
}
.md-preview hr {
  border: 0;
  border-top: 1px solid var(--ag-outline-variant);
  margin: 16px 0;
}
.md-preview a { color: var(--ag-primary); }
.md-preview ul, .md-preview ol { padding-left: 22px; }
```

## app.js

```js
// MD Notes - a tiny Markdown notebook for AntiGem.
// Every note is a real .md file in the app's private data/notes/ folder, named by a stable id.
// No permissions needed: data/ is the app's own folder and sharing is always allowed.

const NOTES_DIR = 'data/notes/';
const EXPORTS_DIR = 'data/exports/';
const MAX_IMPORT_BYTES = 2 * 1024 * 1024; // 2 MB
const MAX_IMPORT_NOTES = 250;
const MAX_TITLE_LEN = 160;
const MAX_BODY_LEN = 200000;

const $ = (id) => document.getElementById(id);
const byteLength = (text) => new TextEncoder().encode(text).length;

/* ---------------- Markdown ---------------- */

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// Strict URL allowlist: absolute http(s)/mailto only, no quotes, angle brackets,
// backslashes or whitespace that could break out of an attribute.
function sanitizeUrl(rawUrl) {
  if (typeof rawUrl !== 'string') return null;
  const trimmed = rawUrl.trim();
  if (!trimmed) return null;
  if (/["'<>\\\s]/.test(trimmed)) return null;

  const schemeMatch = /^([a-zA-Z][a-zA-Z0-9+.-]*):/.exec(trimmed);
  if (!schemeMatch) return null; // no scheme: never link bare/relative/protocol-relative text
  const scheme = schemeMatch[1].toLowerCase();
  if (scheme !== 'https' && scheme !== 'http' && scheme !== 'mailto') return null;

  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === 'https:' || parsed.protocol === 'http:' || parsed.protocol === 'mailto:') {
      return parsed.href;
    }
  } catch (err) { /* not a URL */ }
  return null;
}

// Inline Markdown. Code spans and validated links are tokenized first, then the
// remaining text is escaped, so nothing typed in a note can inject HTML.
function renderInline(text) {
  const tokens = [];
  const stash = (html) => {
    tokens.push(html);
    return '\u0000TOK' + (tokens.length - 1) + '\u0000';
  };

  // 1. inline code first, so its content is never parsed as Markdown
  let work = String(text).replace(/`([^`\r\n]+)`/g, (_, code) =>
    stash('<code>' + escapeHtml(code) + '</code>'));

  // 2. links, validated before anything is escaped
  work = work.replace(/\[([^\]\r\n]+)\]\(([^()\s<>]+)\)/g, (full, label, url) => {
    const safe = sanitizeUrl(url);
    if (!safe) return full; // left as inert text, escaped below
    return stash('<a href="' + escapeHtml(safe) + '" rel="noopener noreferrer">' + escapeHtml(label) + '</a>');
  });

  // 3. escape everything that remains
  work = escapeHtml(work);

  // 4. emphasis on already-escaped text (no lookbehind: old WebViews must parse this)
  work = work
    .replace(/\*\*([^*\r\n]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*\r\n]+)\*/g, '<em>$1</em>')
    .replace(/~~([^~\r\n]+)~~/g, '<del>$1</del>');

  // 5. restore the protected tokens
  return work.replace(/\u0000TOK(\d+)\u0000/g, (_, idx) => tokens[Number(idx)] || '');
}

function renderMarkdown(md) {
  const lines = String(md).replace(/\r\n?/g, '\n').split('\n');
  const out = [];
  let code = null;   // lines of an open fenced block
  let list = null;   // 'ul' | 'ol'
  let para = [];

  const flushPara = () => {
    if (para.length) { out.push('<p>' + para.map(renderInline).join('<br>') + '</p>'); para = []; }
  };
  const closeList = () => {
    if (list) { out.push('</' + list + '>'); list = null; }
  };

  for (const line of lines) {
    if (/^\s*```/.test(line)) {
      flushPara(); closeList();
      if (code) { out.push('<pre><code>' + escapeHtml(code.join('\n')) + '</code></pre>'); code = null; }
      else code = [];
      continue;
    }
    if (code) { code.push(line); continue; }
    if (!line.trim()) { flushPara(); closeList(); continue; }

    const heading = line.match(/^(#{1,6})\s+(.*)$/);
    if (heading) {
      flushPara(); closeList();
      const n = heading[1].length;
      out.push('<h' + n + '>' + renderInline(heading[2]) + '</h' + n + '>');
      continue;
    }
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { flushPara(); closeList(); out.push('<hr>'); continue; }
    if (/^\s*>/.test(line)) {
      flushPara(); closeList();
      out.push('<blockquote><p>' + renderInline(line.replace(/^\s*>\s?/, '')) + '</p></blockquote>');
      continue;
    }

    const ul = line.match(/^\s*[-*+]\s+(.*)$/);
    const ol = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (ul || ol) {
      flushPara();
      const kind = ul ? 'ul' : 'ol';
      if (list !== kind) { closeList(); out.push('<' + kind + '>'); list = kind; }
      out.push('<li>' + renderInline((ul || ol)[1]) + '</li>');
      continue;
    }
    para.push(line.trim());
  }
  if (code) out.push('<pre><code>' + escapeHtml(code.join('\n')) + '</code></pre>');
  flushPara(); closeList();
  return out.join('\n');
}

/* ---------------- Tags and search (pure helpers) ---------------- */

const TAG_TOKEN_REGEX = /(?:^|[\s([.,;!?])#([a-zA-Z][a-zA-Z0-9_-]{0,30})\b/g;

// #tags never come from code, Markdown links or bare URLs.
function stripMarkdownCodeAndUrls(text) {
  return String(text || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`[^`\n]+`/g, ' ')
    .replace(/\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/https?:\/\/\S+/gi, ' ');
}

function extractTags(title, body) {
  const cleaned = stripMarkdownCodeAndUrls(String(title || '') + '\n' + String(body || ''));
  const tags = new Set();
  let match;
  TAG_TOKEN_REGEX.lastIndex = 0;
  while ((match = TAG_TOKEN_REGEX.exec(cleaned)) !== null) tags.add(match[1].toLowerCase());
  return Array.from(tags).sort();
}

// "#tag", "tag:tag" filter by tag; everything else is a text term.
function parseSearchQuery(rawQuery) {
  const tokens = String(rawQuery || '').trim().toLowerCase().split(/\s+/).filter(Boolean);
  const requiredTags = [];
  const textTerms = [];
  for (const token of tokens) {
    if (token.indexOf('tag:') === 0 && token.length > 4) requiredTags.push(token.slice(4));
    else if (token.charAt(0) === '#' && token.length > 1) requiredTags.push(token.slice(1));
    else textTerms.push(token);
  }
  return { textTerms, requiredTags };
}

function filterNotesFor(notes, rawQuery, activeTag) {
  const active = activeTag ? String(activeTag).toLowerCase() : null;
  const { textTerms, requiredTags } = parseSearchQuery(rawQuery);
  const effectiveTags = new Set(requiredTags);
  if (active) effectiveTags.add(active);

  return (Array.isArray(notes) ? notes : []).filter((note) => {
    const title = String(note.title || '').toLowerCase();
    const body = String(note.body || '').toLowerCase();
    const tags = (note.tags || []).map((t) => String(t).toLowerCase());

    for (const tag of effectiveTags) {
      if (tags.indexOf(tag) === -1) return false;
    }
    for (const term of textTerms) {
      const hit = title.indexOf(term) !== -1
        || body.indexOf(term) !== -1
        || tags.some((t) => t.indexOf(term) !== -1);
      if (!hit) return false;
    }
    return true;
  });
}

function collectTags(notes) {
  const counts = new Map();
  for (const note of Array.isArray(notes) ? notes : []) {
    for (const tag of note.tags || []) counts.set(tag, (counts.get(tag) || 0) + 1);
  }
  return Array.from(counts.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([tag, count]) => ({ tag, count }));
}

function createDebounced(fn, delayMs) {
  let timerId = null;
  return (...args) => {
    if (timerId !== null) clearTimeout(timerId);
    timerId = setTimeout(() => { timerId = null; fn(...args); }, delayMs);
  };
}

/* ---------------- Notes, ids and files ---------------- */

const newId = () => Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 7);

// A note file is `# Title` + blank line + body, so every note is valid Markdown.
function splitNote(text) {
  const m = String(text).match(/^#\s+(.*)\n?/);
  if (!m) return { title: '', body: String(text) };
  return { title: m[1].trim(), body: String(text).slice(m[0].length).replace(/^\n+/, '') };
}

function joinNote(title, body) {
  return '# ' + (String(title).trim() || 'Untitled') + '\n\n' + String(body).replace(/\s+$/, '') + '\n';
}

function snippet(text) {
  const flat = String(text)
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/[#>*_`~[\]()!-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  return flat.length > 70 ? flat.slice(0, 70) + '…' : flat;
}

// Control characters (keeping \n and \t) are never stored.
function stripUnsafeChars(str) {
  return String(str || '')
    .replace(/\u0000/g, '')
    .replace(/[\u0001-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, '');
}

// An id is also a file name: only [a-z0-9_-], no dots, slashes or traversal.
function sanitizeNoteId(rawId, fallbackSeed) {
  const base = stripUnsafeChars(rawId || fallbackSeed || 'note')
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 64);
  return base || 'note-' + Date.now().toString(36);
}

function noteToMarkdownDoc(note) {
  const title = stripUnsafeChars(note.title || 'Untitled')
    .replace(/\r?\n/g, ' ')
    .trim()
    .slice(0, MAX_TITLE_LEN) || 'Untitled';
  const body = stripUnsafeChars(note.body || '')
    .replace(/\r\n/g, '\n')
    .slice(0, MAX_BODY_LEN);
  return '# ' + title + '\n\n' + body.replace(/^\n+/, '');
}

async function ensureDir(path) {
  if (!(await AntiGem.fs.exists(path))) await AntiGem.fs.mkdir(path);
}

async function listNotes() {
  await ensureDir(NOTES_DIR);
  const files = (await AntiGem.fs.list(NOTES_DIR))
    .filter((f) => f.type === 'file' && /^[a-z0-9_-]+\.md$/i.test(f.name));
  const notes = [];
  for (const f of files) {
    try {
      const text = await AntiGem.fs.read(f.path);
      const { title, body } = splitNote(text);
      const mtime = f.mtime ? (f.mtime < 1e12 ? f.mtime * 1000 : f.mtime) : 0;
      notes.push({
        id: f.name.slice(0, -3),
        title: title || 'Untitled',
        body,
        tags: extractTags(title, body),
        preview: snippet(body),
        mtime,
      });
    } catch (err) {
      console.error('Skipping unreadable note', f.path, err);
    }
  }
  return notes.sort((a, b) => b.mtime - a.mtime);
}

/* ---------------- Import / export ---------------- */

function parseJsonBundle(rawText) {
  if (typeof rawText !== 'string') throw new Error('Import payload must be text.');
  if (byteLength(rawText) > MAX_IMPORT_BYTES) throw new Error('Import file exceeds the 2 MB size limit.');

  let parsed;
  try {
    parsed = JSON.parse(rawText);
  } catch (err) {
    throw new Error('Invalid JSON syntax.');
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new Error('Bundle root must be a JSON object.');
  }
  if (parsed.format !== 'md-notes-bundle' || parsed.version !== 1) {
    throw new Error('Unsupported or missing bundle format/version.');
  }
  if (!Array.isArray(parsed.notes)) throw new Error('Bundle is missing a valid notes array.');
  if (parsed.notes.length > MAX_IMPORT_NOTES) {
    throw new Error('Bundle exceeds the ' + MAX_IMPORT_NOTES + '-note import limit.');
  }

  return parsed.notes.map((entry, index) => {
    if (!entry || typeof entry !== 'object' || Array.isArray(entry)) {
      throw new Error('Note at index ' + index + ' is not an object.');
    }

    let title = '';
    let body = '';
    if (typeof entry.markdown === 'string') {
      const lines = stripUnsafeChars(entry.markdown).replace(/\r\n/g, '\n').split('\n');
      let start = 0;
      if (lines[0] && /^#\s+/.test(lines[0])) {
        title = lines[0].replace(/^#\s+/, '').trim();
        start = lines[1] === '' ? 2 : 1;
      }
      body = lines.slice(start).join('\n');
    } else {
      if (typeof entry.title !== 'string' && typeof entry.body !== 'string') {
        throw new Error('Note at index ' + index + ' must include title or body.');
      }
      title = stripUnsafeChars(entry.title || 'Untitled').replace(/\r?\n/g, ' ').trim();
      body = stripUnsafeChars(entry.body || '').replace(/\r\n/g, '\n');
    }

    return {
      id: sanitizeNoteId(entry.id, title || 'imported-' + (index + 1)),
      title: (title || 'Untitled').slice(0, MAX_TITLE_LEN),
      body: body.slice(0, MAX_BODY_LEN),
      updatedAt: Number.isFinite(Number(entry.updatedAt)) ? Number(entry.updatedAt) : Date.now(),
    };
  });
}

function parseMarkdownImport(rawText, fallbackName) {
  if (typeof rawText !== 'string') throw new Error('Markdown content must be text.');
  if (byteLength(rawText) > MAX_IMPORT_BYTES) throw new Error('Markdown file exceeds the 2 MB size limit.');

  const normalized = stripUnsafeChars(rawText).replace(/\r\n/g, '\n').slice(0, MAX_BODY_LEN);
  const lines = normalized.split('\n');
  let title = '';
  let bodyStart = 0;
  if (lines[0] && /^#\s+/.test(lines[0])) {
    title = lines[0].replace(/^#\s+/, '').trim();
    bodyStart = lines[1] === '' ? 2 : 1;
  }

  const safeFallbackTitle = stripUnsafeChars(fallbackName || 'imported note')
    .replace(/\.(md|markdown)$/i, '')
    .replace(/[-_]+/g, ' ')
    .trim() || 'Untitled';

  return {
    id: sanitizeNoteId(safeFallbackTitle, 'imported-md'),
    title: (title || safeFallbackTitle).slice(0, MAX_TITLE_LEN),
    body: lines.slice(bodyStart).join('\n'),
    updatedAt: Date.now(),
  };
}

function parseImportFile(text, name) {
  if (/\.(md|markdown)$/i.test(name)) return [parseMarkdownImport(text, name)];
  if (/\.json$/i.test(name)) return parseJsonBundle(text);
  try { return parseJsonBundle(text); } catch (err) { return [parseMarkdownImport(text, name)]; }
}

// Writes imported notes without ever clobbering unless the user chose "overwrite".
async function applyImportedNotes(incoming, existing, mode) {
  const byId = new Map(existing.map((n) => [n.id, n]));
  let written = 0;

  for (const candidate of incoming) {
    let targetId = sanitizeNoteId(candidate.id, candidate.title || 'note');

    if (byId.has(targetId)) {
      if (mode === 'skip') continue;
      if (mode === 'keep-both') {
        const base = targetId;
        do {
          targetId = sanitizeNoteId(base + '-' + Math.random().toString(36).slice(2, 6), 'note');
        } while (byId.has(targetId));
      }
    }
    if (!/^[a-z0-9_-]+$/.test(targetId)) continue; // belt and braces: never a path

    const record = {
      id: targetId,
      title: candidate.title,
      body: candidate.body,
      updatedAt: candidate.updatedAt || Date.now(),
    };
    await AntiGem.fs.write(NOTES_DIR + targetId + '.md', noteToMarkdownDoc(record));
    byId.set(targetId, record);
    written++;
  }
  return written;
}

/* ---------------- State ---------------- */

let allNotes = [];        // cache from the last refresh
let current = null;       // {id, isNew} of the note in the editor
let dirty = false;
let viewMode = 'auto';    // 'auto' | 'split' | 'edit' | 'preview'
let syncScroll = true;
let query = '';
let activeTag = null;
let saveTimer = null;
let saveGen = 0;
let searchTimer = null;
let previewTimer = null;
let statusTimer = null;
let scrollLock = null;
let scrollTimer = null;

const wideQuery = window.matchMedia('(min-width: 820px)');
const isWide = () => wideQuery.matches;

/* ---------------- List view ---------------- */

function showStatus(message, kind) {
  const el = $('statusBanner');
  el.textContent = message; // textContent only: never innerHTML for messages
  el.className = 'status-banner' + (kind ? ' is-' + kind : '');
  el.hidden = false;
  clearTimeout(statusTimer);
  statusTimer = setTimeout(() => { el.hidden = true; }, 6000);
}

function filterNotes() {
  return filterNotesFor(allNotes, query, activeTag);
}

function renderTagBar() {
  const tags = collectTags(allNotes);
  const bar = $('tagBar');
  bar.textContent = '';
  bar.hidden = tags.length === 0;
  if (activeTag && !tags.some((t) => t.tag === activeTag)) activeTag = null;

  for (const { tag, count } of tags) {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'ag-chip' + (tag === activeTag ? ' is-selected' : '');
    chip.textContent = '#' + tag + ' (' + count + ')';
    chip.addEventListener('click', () => {
      activeTag = activeTag === tag ? null : tag;
      AntiGem.device.haptic('selection');
      renderList();
    });
    bar.appendChild(chip);
  }
}

function renderList() {
  const notes = filterNotes();
  const ul = $('noteList');
  ul.textContent = '';
  $('clearSearch').hidden = !$('searchInput').value;

  for (const note of notes) {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.className = 'ag-item';
    btn.type = 'button';

    const avatar = document.createElement('span');
    avatar.className = 'ag-avatar';
    avatar.textContent = '📄';

    const body = document.createElement('span');
    body.className = 'ag-item-body';
    const title = document.createElement('span');
    title.className = 'ag-item-title';
    title.textContent = note.title;
    const sub = document.createElement('span');
    sub.className = 'ag-item-sub';
    sub.textContent = note.preview || 'Empty note';
    body.append(title, sub);

    const trail = document.createElement('span');
    trail.className = 'ag-item-trail meta';
    trail.textContent = note.mtime ? new Date(note.mtime).toLocaleDateString() : '';

    btn.append(avatar, body, trail);
    btn.addEventListener('click', () => {
      AntiGem.device.haptic('selection');
      openNote(note.id);
    });
    li.appendChild(btn);
    ul.appendChild(li);
  }

  const empty = $('empty');
  empty.hidden = notes.length > 0;
  if (!notes.length) {
    const filtering = Boolean(query || activeTag);
    $('emptyIcon').textContent = filtering ? '🔍' : '📝';
    $('emptyTitle').textContent = filtering ? 'No matching notes' : 'No notes yet';
    $('emptyText').textContent = filtering
      ? 'Try another search or clear the filters.'
      : 'Tap ＋ to write your first Markdown note.';
    $('resetFilter').hidden = !filtering;
  }
  renderTagBar();
}

async function refreshList() {
  allNotes = await listNotes();
  renderList();
}

function clearFilters() {
  query = '';
  activeTag = null;
  $('searchInput').value = '';
  renderList();
}

/* ---------------- Editor ---------------- */

function updateDirtyMark() {
  if (!current) return;
  $('editorTitle').textContent = (current.isNew ? 'New note' : 'Edit note') + (dirty ? ' •' : '');
}

function renderPreview() {
  if ($('preview').hidden) return;
  $('preview').innerHTML = renderMarkdown($('bodyInput').value)
    || '<p class="ag-muted">Nothing to preview yet.</p>';
}

// 'auto' splits only on wide screens; 'split' forces both panes; the rest are single-pane.
function setViewMode(mode) {
  if (['auto', 'split', 'edit', 'preview'].indexOf(mode) === -1) mode = 'auto';
  viewMode = mode;
  AntiGem.storage.set('viewMode', mode);

  const wide = isWide();
  const split = mode === 'split' || (mode === 'auto' && wide);
  const showEdit = mode !== 'preview';
  const showPrev = mode === 'preview' || split;

  $('panes').classList.toggle('split', split);
  $('bodyField').hidden = !showEdit;
  $('preview').hidden = !showPrev;

  document.querySelectorAll('.mode-btn').forEach((btn) => {
    const active = btn.dataset.mode === mode;
    btn.classList.toggle('is-active', active);
    btn.setAttribute('aria-pressed', String(active));
  });

  if (showPrev) renderPreview();
}

function bindScrollPair(a, b, key) {
  a.addEventListener('scroll', () => {
    if (!syncScroll) return;
    if (scrollLock && scrollLock !== key) return;
    scrollLock = key;
    const maxA = a.scrollHeight - a.clientHeight;
    const maxB = b.scrollHeight - b.clientHeight;
    if (maxA > 0 && maxB > 0) b.scrollTop = Math.round((a.scrollTop / maxA) * maxB);
    clearTimeout(scrollTimer);
    scrollTimer = setTimeout(() => { scrollLock = null; }, 60);
  }, { passive: true });
}

function showEditor() {
  $('listView').hidden = true;
  $('editorView').hidden = false;
  updateDirtyMark();
  setViewMode(viewMode);
}

function hideEditor() {
  clearTimeout(saveTimer); saveTimer = null;
  clearTimeout(previewTimer); previewTimer = null;
  $('editorView').hidden = true;
  $('listView').hidden = false;
  current = null;
  dirty = false;
}

async function openNote(id) {
  const text = await AntiGem.fs.read(NOTES_DIR + id + '.md');
  const { title, body } = splitNote(text);
  current = { id, isNew: false };
  $('titleInput').value = title;
  $('bodyInput').value = body;
  dirty = false;
  showEditor();
}

function newNote() {
  current = { id: newId(), isNew: true };
  $('titleInput').value = '';
  $('bodyInput').value = '';
  dirty = false;
  showEditor();
  $('titleInput').focus();
}

function markDirty() {
  if (!current) return;
  dirty = true;
  updateDirtyMark();
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => saveNote({ auto: true }), 400);
  if (!$('preview').hidden) {
    clearTimeout(previewTimer);
    previewTimer = setTimeout(renderPreview, 150);
  }
}

// Debounced autosave with a generation counter: an older async write can
// never overwrite the UI state of a newer one.
async function saveNote(opts) {
  const auto = Boolean(opts && opts.auto);
  if (!current) return;
  clearTimeout(saveTimer);
  saveTimer = null;

  const gen = ++saveGen;
  const id = current.id;
  const title = $('titleInput').value.trim() || 'Untitled';
  const body = $('bodyInput').value;

  try {
    await AntiGem.fs.write(NOTES_DIR + id + '.md', joinNote(title, body));
  } catch (err) {
    console.error(err);
    if (!auto) AntiGem.ui.toast('Could not save');
    return;
  }
  if (gen !== saveGen) return; // a newer save is already in flight

  $('titleInput').value = title;
  current.isNew = false;
  dirty = false;
  updateDirtyMark();

  const entry = { id, title, body, tags: extractTags(title, body), preview: snippet(body), mtime: Date.now() };
  const existing = allNotes.find((n) => n.id === id);
  if (existing) Object.assign(existing, entry);
  else allNotes.unshift(entry);

  if (!auto) {
    AntiGem.device.haptic('success');
    AntiGem.ui.toast('Saved');
  }
}

async function flushSave() {
  clearTimeout(saveTimer);
  saveTimer = null;
  if (current && dirty) await saveNote({ auto: true });
}

async function requestClose() {
  if (viewMode === 'preview') { setViewMode('auto'); return; }
  await flushSave();
  if (dirty) {
    const discard = await AntiGem.ui.confirm({
      title: 'Discard changes?',
      message: 'This note has unsaved changes.',
      ok: 'Discard',
      cancel: 'Keep editing',
      destructive: true,
    });
    if (!discard) return;
    dirty = false;
  }
  hideEditor();
  await refreshList();
}

async function deleteNote() {
  if (!current) return;
  const ok = await AntiGem.ui.confirm({
    title: 'Delete note?',
    message: 'The .md file will be deleted from this app.',
    ok: 'Delete',
    cancel: 'Keep',
    destructive: true,
  });
  if (!ok) return;

  clearTimeout(saveTimer); saveTimer = null;
  saveGen++; // invalidate any in-flight save's UI update
  dirty = false;
  await AntiGem.fs.delete(NOTES_DIR + current.id + '.md');
  AntiGem.device.haptic('warning');
  AntiGem.ui.toast('Deleted');
  hideEditor();
  await refreshList();
}

function currentMarkdown() {
  return noteToMarkdownDoc({ title: $('titleInput').value, body: $('bodyInput').value });
}

async function shareNote() {
  const title = $('titleInput').value.trim() || 'Markdown note';
  await AntiGem.device.share({ title, text: currentMarkdown() });
}

async function copyNote() {
  await AntiGem.device.copy(currentMarkdown());
  AntiGem.ui.toast('Copied');
}

async function exportNote() {
  if (!current) return;
  const doc = currentMarkdown();
  const slug = sanitizeNoteId(current.id, 'note');
  await ensureDir(EXPORTS_DIR);
  await AntiGem.fs.write(EXPORTS_DIR + slug + '.md', doc);
  await AntiGem.device.copy(doc);
  AntiGem.ui.toast('Saved .md and copied');
}

/* ---------------- Backup / restore ---------------- */

async function backupAll() {
  const notes = await listNotes();
  if (!notes.length) { AntiGem.ui.toast('No notes to back up'); return; }

  const payload = {
    format: 'md-notes-bundle',
    version: 1,
    exportedAt: new Date().toISOString(),
    notes: notes.map((n) => ({ id: n.id, title: n.title, body: n.body, updatedAt: n.mtime })),
  };
  const text = JSON.stringify(payload, null, 2);
  const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
  const path = EXPORTS_DIR + 'md-notes-' + stamp + '.json';

  await ensureDir(EXPORTS_DIR);
  await AntiGem.fs.write(path, text);
  await AntiGem.device.copy(text);
  AntiGem.device.haptic('success');
  showStatus('Backup saved to ' + path + ' and copied to the clipboard.', 'success');
}

async function restoreFromFile(file) {
  if (!file) return;
  if (file.size > MAX_IMPORT_BYTES) {
    showStatus('Import file exceeds the 2 MB size limit.', 'error');
    return;
  }

  const text = await file.text();
  const name = file.name || 'import.md';

  let incoming;
  try {
    incoming = parseImportFile(text, name);
  } catch (err) {
    showStatus(err.message || 'Could not parse that file.', 'error');
    return;
  }
  if (!incoming.length) { showStatus('Nothing to import in that file.', 'error'); return; }

  await ensureDir(NOTES_DIR);
  const existing = await listNotes();
  const existingIds = new Set(existing.map((n) => n.id));
  const hasConflicts = incoming.some((n) => existingIds.has(n.id));

  let mode = 'keep-both';
  if (hasConflicts) {
    const choice = await AntiGem.ui.sheet({
      title: 'Some notes already exist',
      items: [
        { id: 'keep-both', label: 'Keep both (new copies)', icon: '➕' },
        { id: 'overwrite', label: 'Overwrite existing', icon: '✏️', destructive: true },
        { id: 'skip', label: 'Skip existing', icon: '⏭️' },
      ],
    });
    if (!choice) return;
    mode = choice;
  }

  const ok = await AntiGem.ui.confirm({
    title: 'Import ' + incoming.length + ' note' + (incoming.length === 1 ? '' : 's') + '?',
    message: 'They will be added to MD Notes.',
    ok: 'Import',
    cancel: 'Cancel',
  });
  if (!ok) return;

  try {
    const written = await applyImportedNotes(incoming, existing, mode);
    AntiGem.device.haptic('success');
    showStatus(written + ' note' + (written === 1 ? '' : 's') + ' imported.', 'success');
    await refreshList();
  } catch (err) {
    console.error(err);
    showStatus('Import failed: ' + (err.message || 'write error'), 'error');
  }
}

async function openMenu() {
  const choice = await AntiGem.ui.sheet({
    title: 'MD Notes',
    items: [
      { id: 'backup', label: 'Back up all notes (JSON)', icon: '💾' },
      { id: 'restore', label: 'Import notes from a file', icon: '📥' },
    ],
  });
  if (choice === 'backup') await backupAll();
  if (choice === 'restore') $('importFile').click();
}

/* ---------------- Wiring ---------------- */

$('menuBtn').addEventListener('click', openMenu);
$('newBtn').addEventListener('click', newNote);
$('fabNew').addEventListener('click', newNote);
$('resetFilter').addEventListener('click', clearFilters);
$('clearSearch').addEventListener('click', clearFilters);

const runSearch = createDebounced(() => {
  query = $('searchInput').value.trim();
  renderList();
}, 100);
$('searchInput').addEventListener('input', runSearch);

$('backBtn').addEventListener('click', requestClose);
$('saveBtn').addEventListener('click', () => saveNote({ auto: false }));
$('deleteBtn').addEventListener('click', deleteNote);
$('shareBtn').addEventListener('click', shareNote);
$('copyBtn').addEventListener('click', copyNote);
$('exportBtn').addEventListener('click', exportNote);

document.querySelectorAll('.mode-btn').forEach((btn) => {
  btn.addEventListener('click', () => setViewMode(btn.dataset.mode));
});

$('syncScroll').addEventListener('change', () => {
  syncScroll = $('syncScroll').checked;
  AntiGem.storage.set('syncScroll', syncScroll);
});

$('titleInput').addEventListener('input', markDirty);
$('bodyInput').addEventListener('input', markDirty);

bindScrollPair($('bodyInput'), $('preview'), 'edit');
bindScrollPair($('preview'), $('bodyInput'), 'preview');

// Links in the preview are re-verified at click time and open in the system browser.
$('preview').addEventListener('click', (e) => {
  const link = e.target.closest('a');
  if (!link) return;
  e.preventDefault();
  const href = sanitizeUrl(link.getAttribute('href'));
  if (href) AntiGem.device.openUrl(href);
});

$('importFile').addEventListener('change', async (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = '';
  if (file) await restoreFromFile(file);
});

wideQuery.addEventListener('change', () => { if (!$('editorView').hidden) setViewMode(viewMode); });

// Back: editor first, then filters, then the app.
AntiGem.onBack(() => {
  if (!$('editorView').hidden) { requestClose(); return true; }
  if (query || activeTag || $('searchInput').value) { clearFilters(); return true; }
  return false;
});

AntiGem.on('resume', () => { if (!$('listView').hidden) refreshList(); });
AntiGem.on('pause', () => { flushSave(); });

// Flush pending edits whenever the app is hidden or unloaded.
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'hidden') flushSave();
});
window.addEventListener('pagehide', () => { flushSave(); });

// Init: restore UI preferences, then load the notes.
(async function init() {
  await AntiGem.ready;
  viewMode = AntiGem.storage.get('viewMode', 'auto') || 'auto';
  syncScroll = AntiGem.storage.get('syncScroll', true) !== false;
  $('syncScroll').checked = syncScroll;
  try {
    await refreshList();
  } catch (err) {
    console.error(err);
    showStatus('Could not load notes.', 'error');
  }
})();
```

## Run it

On this phone the app already lives at `~/mini-apps/md-notes`. Open **Mini Apps → MD Notes** in AntiGem (development apps need developer mode). To recreate it elsewhere, save the four files above into `~/mini-apps/md-notes/` and open it the same way. Editing any file while it is open hot-reloads it.

## Test it

- Tap ＋, write a title and some Markdown with a `#tag`, press **Save**, then go back. The tag chip appears on the list.
- Search `#tag`, `tag:tag` or a plain word; tap a chip to toggle it; ✕ clears.
- On a wide screen the editor and live preview sit side by side (Auto); use the Split/Edit/Preview buttons and try **Sync scroll**.
- Back in Preview returns to Edit; Back in Edit flushes and closes, asking only if something could not be saved.
- Menu ⋮ → **Back up all notes** writes `data/exports/md-notes-*.json` and copies it to the clipboard; **Import notes from a file** reads `.json` bundles or `.md` files (2 MB / 250 notes max).
- Logs: `AntiGem.dev.console()` inside the app, or
  `tail -f ~/.antigem/mini-apps/com.example.mdnotes/console.log`.
- Data: `~/.antigem/mini-apps/com.example.mdnotes/files/notes/` holds the `.md` files.

## Package it

Sign it with the phone's developer key when you want to install or share it as a real app:

```bash
node ~/mini-apps/tools/agapp.mjs sign ~/mini-apps/md-notes --key dev.agkey
```

The result is an `.agapp` in `~/mini-apps-dist/` that installs on any AntiGem with the same developer key.

## Customize

- **Change the id** (`com.example.mdnotes`) before installing: app data is stored under the id forever, so pick your own reverse-domain id first.
- Add a 192×192 `icon.png` and `"icon": "icon.png"` to the manifest for a real icon (otherwise a letter icon is generated).
- The CSP keeps `'unsafe-inline'`/`'unsafe-eval'` for scripts because AntiGem injects the SDK into the page; tighten it only after checking on a device.
- Limits live at the top of `app.js` (`MAX_IMPORT_BYTES`, `MAX_IMPORT_NOTES`, `MAX_TITLE_LEN`, `MAX_BODY_LEN`); the split point is the `820px` media query and `wideQuery`.

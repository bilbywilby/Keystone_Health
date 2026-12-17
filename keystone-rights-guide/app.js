const AG = window.AntiGem;
const $ = (id) => document.getElementById(id);

let lang = AG.storage.get('lang', 'en');
let bookmarks = AG.storage.get('bookmarks', []);
let currentTopic = null;

// Content is limited to what the project sources state; it is a research aid, not legal advice.
const TOPICS = [
  {
    id: 'act52',
    cat: { en: 'Cost-sharing', es: 'Costo compartido' },
    title: { en: 'Act 52 of 2025 (SB 88): diagnostic breast imaging', es: 'Acto 52 de 2025 (SB 88): imágenes diagnósticas de mama' },
    body: {
      en: 'Covered diagnostic and supplemental breast imaging should have $0 cost-sharing for state-regulated commercial and Pennie plans. It applies to fully insured plans. If a plan applied a deductible, copay or coinsurance, compare the EOB patient share with $0 and keep the itemized statement with CPT and ICD-10 codes. Self-funded ERISA plans follow federal rules instead, and Medicare or Medicaid follow their own programs.',
      es: 'Las imágenes diagnósticas y suplementarias de mama cubiertas deben tener $0 de costo compartido en planes comerciales regulados por el estado y planes Pennie. Aplica a planes totalmente asegurados. Si el plan aplicó deducible, copago o coseguro, compare el costo del EOB con $0 y guarde el estado de cuenta detallado con códigos CPT e ICD-10. Los planes autofinanciados ERISA siguen reglas federales, y Medicare o Medicaid siguen sus propios programas.',
    },
  },
  {
    id: 'act85',
    cat: { en: 'Behavioral health', es: 'Salud conductual' },
    title: { en: 'Act 85 of 2026 (HB 2464): SUD services', es: 'Acto 85 de 2026 (HB 2464): servicios SUD' },
    body: {
      en: 'Act 85 of 2026 amends Article VI-A of the Insurance Company Law for inpatient detox, non-hospital residential and outpatient substance use disorder services on state-regulated plans. It becomes effective December 21, 2026. For non-hospital residential or outpatient SUD benefits, a licensed physician or psychologist certification and referral is part of the record. Federal MHPAEA parity also applies where it covers the plan.',
      es: 'El Acto 85 de 2026 enmienda el Artículo VI-A de la Ley de Compañías de Seguros para desintoxicación hospitalaria, residencial no hospitalaria y servicios ambulatorios de trastorno por uso de sustancias en planes regulados por el estado. Entra en vigor el 21 de diciembre de 2026. Para beneficios residenciales no hospitalarios o ambulatorios SUD, la certificación y referencia de un médico o psicólogo con licencia forma parte del expediente. La paridad federal MHPAEA también aplica cuando cubre el plan.',
    },
  },
  {
    id: 'act68',
    cat: { en: 'Appeals', es: 'Apelaciones' },
    title: { en: 'Act 68 of 1998, Art. XXI: appeals and external review', es: 'Acto 68 de 1998, Art. XXI: apelaciones y revisión externa' },
    body: {
      en: 'Article XXI (40 P.S. 991.2101 et seq.) covers grievance and appeal rights including external review. A standard external review request can be filed within 4 months of the final adverse benefit determination (40 P.S. 991.2164e). Keep the adverse determination letter with its date and CARC/RARC codes. A representative needs a signed authorized representative form; expedited review needs physician certification of urgency.',
      es: 'El Artículo XXI (40 P.S. 991.2101 y siguientes) cubre derechos de queja y apelación, incluida la revisión externa. Una solicitud de revisión externa estándar puede presentarse dentro de 4 meses de la determinación adversa final (40 P.S. 991.2164e). Guarde la carta de determinación adversa con su fecha y códigos CARC/RARC. Un representante necesita un formulario firmado de representante autorizado; la revisión expedita necesita certificación médica de urgencia.',
    },
  },
  {
    id: 'planscope',
    cat: { en: 'Plan types', es: 'Tipos de plan' },
    title: { en: 'Which rules apply to my plan?', es: '¿Qué reglas aplican a mi plan?' },
    body: {
      en: 'Pennsylvania insurance provisions apply to state-regulated commercial plans, including Pennie exchange plans and fully insured group or individual policies. Self-insured employer plans governed by ERISA, Medicare and Medicaid follow separate federal or program rules with different routing. Check the plan document or member card: fully insured plans are regulated by the state, self-funded plans usually are not.',
      es: 'Las disposiciones de seguros de Pensilvania aplican a planes comerciales regulados por el estado, incluidos los planes del mercado Pennie y pólizas individuales o grupales totalmente aseguradas. Los planes de empleador autofinanciados bajo ERISA, Medicare y Medicaid siguen reglas federales o de programa separadas. Revise el documento del plan o la tarjeta: los planes totalmente asegurados son regulados por el estado, los autofinanciados generalmente no.',
    },
  },
];

function t(obj) { return obj[lang] || obj.en; }

function renderChips() {
  const box = $('topicChips');
  box.innerHTML = '';
  const cats = [...new Set(TOPICS.map((x) => t(x.cat)))];
  for (const c of cats) {
    const b = document.createElement('button');
    b.className = 'ag-chip';
    b.textContent = c;
    b.onclick = () => { $('search').value = c; renderList(); AG.device.haptic('selection'); };
    box.appendChild(b);
  }
}

function matches(topic, q) {
  if (!q) return true;
  const hay = (t(topic.title) + ' ' + t(topic.body) + ' ' + t(topic.cat)).toLowerCase();
  return hay.includes(q.toLowerCase());
}

function renderList() {
  const q = $('search').value.trim();
  const list = $('topicList');
  list.innerHTML = '';
  const items = TOPICS.filter((x) => matches(x, q));
  if (!items.length) {
    list.innerHTML = '<div class="ag-empty"><div class="ag-empty-icon">🔎</div><div class="ag-empty-title">No matches</div><p>Try another word or clear the search.</p></div>';
    return;
  }
  for (const topic of items) {
    const card = document.createElement('button');
    card.className = 'ag-card ag-card-outlined topic-item';
    card.style.textAlign = 'left';
    card.innerHTML = '<div class="topic-cat">' + t(topic.cat) + (bookmarks.includes(topic.id) ? ' ★' : '') + '</div><div class="ag-card-title">' + t(topic.title) + '</div>';
    card.onclick = () => openTopic(topic);
    list.appendChild(card);
  }
}

function renderBookmarks() {
  const list = $('topicList');
  list.innerHTML = '';
  const items = TOPICS.filter((x) => bookmarks.includes(x.id));
  if (!items.length) {
    list.innerHTML = '<div class="ag-empty"><div class="ag-empty-icon">★</div><div class="ag-empty-title">No bookmarks</div><p>Open a topic and tap Bookmark.</p></div>';
    return;
  }
  for (const topic of items) {
    const card = document.createElement('button');
    card.className = 'ag-card ag-card-outlined topic-item';
    card.style.textAlign = 'left';
    card.innerHTML = '<div class="topic-cat">' + t(topic.cat) + '</div><div class="ag-card-title">' + t(topic.title) + '</div>';
    card.onclick = () => openTopic(topic);
    list.appendChild(card);
  }
}

function openTopic(topic) {
  currentTopic = topic;
  $('detailTitle').textContent = t(topic.title);
  $('detailBody').textContent = t(topic.body);
  $('bookmarkBtn').textContent = bookmarks.includes(topic.id) ? (lang === 'en' ? 'Remove bookmark' : 'Quitar marcador') : (lang === 'en' ? 'Bookmark' : 'Marcar');
  $('detailCard').classList.remove('hidden');
  $('detailCard').scrollIntoView({ behavior: 'smooth' });
}

function applyLang() {
  document.documentElement.lang = lang;
  $('appTitle').textContent = lang === 'en' ? 'Rights Guide' : 'Guía de Derechos';
  $('langBtn').textContent = lang === 'en' ? 'ES' : 'EN';
  $('searchLabel').textContent = lang === 'en' ? 'Search topics' : 'Buscar temas';
  document.querySelector('[data-tab="topics"] .ag-navbar-label').textContent = lang === 'en' ? 'Topics' : 'Temas';
  document.querySelector('[data-tab="bookmarks"] .ag-navbar-label').textContent = lang === 'en' ? 'Bookmarks' : 'Marcadores';
  AG.storage.set('lang', lang);
  renderChips();
  renderList();
  if (!$('detailCard').classList.contains('hidden') && currentTopic) openTopic(currentTopic);
}

$('langBtn').addEventListener('click', () => {
  lang = lang === 'en' ? 'es' : 'en';
  AG.device.haptic('selection');
  applyLang();
});

$('search').addEventListener('input', renderList);

$('backBtn').addEventListener('click', () => {
  $('detailCard').classList.add('hidden');
  currentTopic = null;
});

$('bookmarkBtn').addEventListener('click', () => {
  if (!currentTopic) return;
  if (bookmarks.includes(currentTopic.id)) bookmarks = bookmarks.filter((x) => x !== currentTopic.id);
  else bookmarks.push(currentTopic.id);
  AG.storage.set('bookmarks', bookmarks);
  AG.device.haptic('success');
  $('bookmarkBtn').textContent = bookmarks.includes(currentTopic.id) ? (lang === 'en' ? 'Remove bookmark' : 'Quitar marcador') : (lang === 'en' ? 'Bookmark' : 'Marcar');
  renderList();
});

$('shareTopic').addEventListener('click', () => {
  if (!currentTopic) return;
  AG.device.share({ title: t(currentTopic.title), text: t(currentTopic.title) + '\n\n' + t(currentTopic.body) });
});

$('navbar').addEventListener('click', (e) => {
  const item = e.target.closest('.ag-navbar-item');
  if (!item) return;
  document.querySelectorAll('.ag-navbar-item').forEach((el) => el.classList.toggle('is-active', el === item));
  $('search').closest('.ag-field').classList.toggle('hidden', item.dataset.tab !== 'topics');
  $('topicChips').classList.toggle('hidden', item.dataset.tab !== 'topics');
  $('detailCard').classList.add('hidden');
  if (item.dataset.tab === 'bookmarks') renderBookmarks(); else renderList();
});

AntiGem.onBack(() => {
  if (!$('detailCard').classList.contains('hidden')) {
    $('detailCard').classList.add('hidden');
    currentTopic = null;
    return true;
  }
  return false;
});

applyLang();

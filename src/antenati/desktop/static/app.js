// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
import { Viewer } from './viewer.js';

const $ = (selector, root = document) => root.querySelector(selector);
const view = $('#view');
let messages = {}, state, jobs = { download: null, search: null };
let current = null;         // the register on screen: its data, the parts of the page, and what is chosen
let place = '';

// Text and elements. Everything that comes from pages or models goes through textContent, never through HTML.
function t(message, values = {}) {
  return (messages[message] ?? message).replace(/\{(\w+)\}/g, (_, name) => values[name] ?? '');
}
function el(tag, attributes = {}, ...children) {
  const [name, ...classes] = tag.split('.');
  const node = document.createElement(name);
  if (classes.length) node.className = classes.join(' ');
  for (const [key, value] of Object.entries(attributes)) {
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key in node && typeof value !== 'string') node[key] = value;
    else if (value !== undefined && value !== null && value !== false) node.setAttribute(key, value === true ? '' : value);
  }
  fill(node, ...children);
  return node;
}
function fill(node, ...children) {
  node.replaceChildren(...children.flat(Infinity).filter(c => c !== null && c !== undefined && c !== false));
}
const ICONS = {
  registers: 'M4 5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2zM4 20a2 2 0 0 0 2 1h13v-3M9 7h6', add: 'M12 5v14M5 12h14', reader: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z',
  about: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 11v5M12 8v.01', heart: 'M12 20s-7-4.6-9-9c-1.500-3.500.5-7 4-7 2.200 0 3.900 1.200 5 3 1.100-1.800 2.800-3 5-3 3.500 0 5.500 3.500 4 7-2 4.400-9 9-9 9z',
  confirmed: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM8 12.500l2.700 2.700L16 9.500', similar: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM7.500 13c1.500-2.200 3-2.200 4.500-1s3 1.200 4.500-1', to_check: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z',
  whole: 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5', target: 'M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM12 2v4M12 18v4M2 12h4M18 12h4', marker: 'M4 20h16M7 15l9-10 4 3.500-9 9.500H7z', out: 'M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5',
  next: 'M9 5l7 7-7 7', back: 'M15 5l-7 7 7 7', plus: 'M12 6v12M6 12h12', minus: 'M6 12h12', folder: 'M3 6a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z', search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l5 5', save: 'M12 4v11M7 11l5 5 5-5M5 20h14',
};
function icon(name, extra = '') {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('class', `i ${extra}`); svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', ICONS[name]); svg.append(path);
  return svg;
}
const link = (url, text) => el('a', { href: url, onclick: e => { e.preventDefault(); act('open_website', { url }); } }, text);
const usd = value => `${value.toFixed(2)} USD`;
const time = seconds => new Date(seconds * 1000).toLocaleString(document.documentElement.lang, { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });

async function call(action, body = {}) {
  let answer;
  try {
    answer = await (await fetch(`/api/${action}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })).json();
  } catch { throw new Error(t('The app does not answer. Close it and open it again.')); }
  if (answer.error) throw Object.assign(new Error(explain(answer.error)), { code: answer.error.code });
  return answer.result;
}
async function act(action, body) {  // for buttons: a failure is shown and stops there
  try { return await call(action, body); } catch (e) { toast(e.message); return undefined; }
}
function explain({ code, message }) {
  const known = {
    bad_surname: t('Write surnames of at least three letters, without given names, separated by commas.'), bad_pages: t('These pages do not exist in the register. Write for example 1-20, or 3,7,12.'),
    no_images: t('There are no images in this folder. Choose the one that directly contains them.'), missing_key: t('OpenRouter needs an API key. Add it in "Who reads the pages".'),
    network: t('The site does not answer. Check the connection and try again.'), url_trust: t('This is not an address of the Portale Antenati. Copy it from the page of the register.'),
    waf_challenge: t('The portal is refusing automatic requests. Try again later.'), busy: t('Wait for the current operation to finish.'), folder_missing: t('The folder of this register was moved or deleted.'),
  };
  return known[code] ?? message;
}
let toastTimer;
function toast(text) {
  const box = $('#toast'); box.textContent = text; box.classList.add('on');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => box.classList.remove('on'), 6000);
}

// Menu
function menu() {
  const item = (hash, name, text) => el('a', { href: hash, title: text, 'aria-current': place.startsWith(hash) || (hash === '#registers' && place.startsWith('#register/')) ? 'page' : null }, icon(name), el('span', {}, text));
  fill($('#menu'), 
    el('div.name', {}, 'Antenati'), item('#registers', 'registers', t('My registers')), item('#add', 'add', t('Add a register')), item('#readers', 'reader', t('Who reads the pages')), ...work(),
    el('div.end', {}, state.update && el('a', { href: '#about', title: t('New version {version}', { version: state.update.version }) }, icon('save'), el('span', {}, t('New version {version}', { version: state.update.version }))),
      item('#about', 'about', t('About')), el('a', { href: state.support, title: t('Support the project'), onclick: e => { e.preventDefault(); act('open_website', { url: state.support }); } }, icon('heart'), el('span', {}, t('Support the project')))));
}
// The bars are kept and updated in place, all from the same answer, so that they never disagree.
const RUNNING = { download: ['Downloading', 'cancel_download'], search: ['Searching', 'cancel_search'] };
const bars = {};
function progress(job) {
  const bar = el('progress', { max: 1, value: 0 }), text = el('span');
  const update = j => { bar.max = j.total || 1; bar.value = j.done; text.textContent = t('{done} of {total} pages', j); };
  update(job);
  return { bar, text, update };
}
function work() {
  return Object.entries(RUNNING).map(([name, [title, stop]]) => {
    const job = jobs[name];
    if (job?.state !== 'running') { delete bars[name]; return null; }
    if (!bars[name]) {
      const p = progress(job), text = { Downloading: t('Downloading'), Searching: t('Searching') }[title];
      bars[name] = { ...p, node: el('div.work', {}, el('b', {}, text), p.bar, p.text, el('button.b', { onclick: () => act(stop) }, t('Stop'))) };
    }
    return bars[name].node;
  });
}

// My registers
async function registersPage() {
  fill(view, el('div.page', {}, el('h1', {}, t('My registers')), el('div.skeleton'), el('div.skeleton')));
  const list = await call('registers');
  const line = r => el('li', {}, el('a', { href: `#register/${r.id}` },
    r.exists && r.pages ? el('img', { src: `/image/${r.id}/1?width=120`, alt: '', loading: 'lazy' }) : el('span.none'),
    el('div', {}, el('b', {}, r.title), el('small', {}, r.exists ? t('{pages} pages', r) : t('Folder not found: {folder}', r)), el('small', {}, r.surnames.length ? r.surnames.join(', ') : t('No surname searched yet'))),
    el('div.counts', {}, r.confirmed > 0 && el('span.tag.confirmed', {}, t('{confirmed} confirmed', r)), r.similar + r.to_check > 0 && el('span.tag', {}, t('{count} to check', { count: r.similar + r.to_check }))), icon('next')));
  fill(view, el('div.page', {},
    el('div.head', {}, el('h1.grow', {}, t('My registers')), list.length > 0 && el('a.b.main', { href: '#add' }, icon('add'), t('Add a register'))),
    list.length ? el('ul.registers', {}, list.map(line)) : el('div.empty', {}, el('h2', {}, t('Start from a register')),
      el('p', {}, t('Find it on the Portale Antenati, copy its address and paste it here. Then you can search for surnames in its pages.')),
      el('div.row', {}, el('a.b.main', { href: '#add' }, t('Add a register')), el('button.b', { onclick: () => act('open_website', { url: 'https://antenati.cultura.gov.it/' }) }, t('Open the Portale Antenati'))))));
}

// Add a register
function addPage() {
  const preview = el('div.stack', { 'aria-live': 'polite' }), address = el('input', { type: 'url', placeholder: 'https://antenati.cultura.gov.it/ark:/12657/…', autocomplete: 'off', spellcheck: false });
  let shown = '', typing;
  // The register is read as soon as the address is there: no button to press.
  const look = async () => {
    clearTimeout(typing);
    const url = address.value.trim();
    if (url === shown) return;
    shown = url;
    if (!url) { fill(preview); return; }
    fill(preview, el('div.panel.loading', { role: 'status' }, el('span.spinner'), el('div', {}, el('b', {}, t('Reading the details of the register…')), el('p.soft', {}, t('The portal may take a few seconds. Nothing is downloaded yet.')))));
    try {
      const found = await call('preview', { url });
      if (url === shown) fill(preview, downloadForm(url, found));
    } catch (e) { if (url === shown) fill(preview, el('div.note.bad', {}, e.message, el('div', {}, el('button.b', { type: 'button', onclick: () => { shown = ''; look(); } }, t('Try again'))))); }
  };
  address.addEventListener('paste', () => setTimeout(look)); address.addEventListener('change', look);
  address.addEventListener('input', () => { clearTimeout(typing); if (!address.value.trim() || /^https:\/\/\S+\/ark:\/\d+\/\S+/.test(address.value.trim())) typing = setTimeout(look, 900); });
  fill(view, el('div.page', {}, el('h1', {}, t('Add a register')),
    el('form.panel.stack', { onsubmit: e => { e.preventDefault(); look(); } }, el('h2', {}, t('From the Portale Antenati')),
      el('label', {}, t('Address of the register'), ' ', el('small', {}, t('Paste it here: copy it from the browser, on the page that shows the images.')), address),
      el('div', {}, el('button.b', { type: 'button', onclick: () => act('open_website', { url: 'https://antenati.cultura.gov.it/' }) }, icon('out'), t('Open the Portale Antenati')))), preview,
    el('div.panel.stack', {}, el('h2', {}, t('From this computer')), el('p.soft', {}, t('A folder of photos or scans you already have. The files stay where they are.')),
      el('div', {}, el('button.b', { onclick: async () => { const id = await act('add_folder'); if (id) location.hash = `#register/${id}`; } }, icon('folder'), t('Choose a folder'))))));
  address.focus();
}
function downloadForm(url, found) {
  const where = el('input', { value: state.settings.download_folder, readOnly: true }), first = el('input', { type: 'number', min: 1, max: found.pages, value: 1 }), last = el('input', { type: 'number', min: 1, max: found.pages, value: found.pages });
  const size = el('select', {}, el('option', { value: '0' }, t('Full size')), el('option', { value: '3000' }, '3000 px'), el('option', { value: '2000' }, '2000 px')), names = el('input', { type: 'checkbox' });
  const wanted = ['Titolo', 'Tipologia', 'Datazione', 'Contesto archivistico', 'Conservato da'];
  const start = async e => {
    e.preventDefault();
    const range = { first: Number(first.value), last: Number(last.value) };
    if (!(range.first >= 1 && range.first <= range.last && range.last <= found.pages)) return toast(t('These pages do not exist in the register. Write for example 1-20, or 3,7,12.'));
    if (await act('download', { url, folder: where.value, size: Number(size.value), ...range, descriptive_names: names.checked }) === undefined) return;
    await poll(); progressPanel(form);
  };
  const form = el('form.panel.stack', { onsubmit: start }, el('h2', {}, t('{pages} pages', found)),
    el('dl', {}, found.metadata.filter(m => wanted.includes(m.label)).map(m => [el('dt', {}, m.label), el('dd', {}, m.value)])),
    el('label', {}, t('Save in'), el('div.row', {}, el('div.grow', {}, where), el('button.b', { type: 'button', onclick: async () => {
      const chosen = await act('choose_folder');
      if (chosen) { where.value = chosen; state.settings = await act('set_settings', { download_folder: chosen }) ?? state.settings; }
    } }, t('Change')))),
    el('details', {}, el('summary', {}, t('Options')), el('div.stack', {}, el('div.fields', {}, el('label', {}, t('From page'), first), el('label', {}, t('To page'), last), el('label', {}, t('Image size'), size)),
      el('label.check', {}, names, t('Add the archive codes to the file names')))),
    el('div', {}, el('button.b.main', {}, icon('save'), t('Download'))));
  return form;
}
function progressPanel(form) {
  const p = progress(jobs.download), panel = el('div.panel.stack', {}, el('h2', {}, t('Downloading')), p.bar, el('p', { role: 'status' }, p.text));
  form.replaceWith(panel);
  watch(() => {
    if (!panel.isConnected) return false;
    const job = jobs.download;
    p.update(job);
    if (job.state === 'running') return true;
    const open = job.register && el('a.b.main', { href: `#register/${job.register}` }, t('Open the register'));
    if (job.state === 'done' && !job.failed) fill(panel, el('div.note.good', {}, t('The register is on your computer.')), el('div', {}, open));
    else fill(panel, el('div.note.warn', {}, job.error ?? (job.failed ? t('{failed} pages could not be downloaded. Download the register again to complete it: the others are kept.', job) : t('Download stopped. Start it again to complete it: the pages already here are kept.'))), el('div', {}, open));
    return false;
  });
}

// One register: results on the left, the page on the right. The page never moves by itself: what changes around it has a fixed height.
const person = f => f.acts.length ? f.acts.flatMap(a => a.people.map(p => p.name)).join(', ') : `“${f.written_as}”`;
const details = f => {
  const act = f.acts[0];
  if (!act) return f.reread ? t('Seen once, not found when reading again') : t('Seen once, not read again');
  return [f.acts.length === 1 && act.people.length === 1 && act.people[0].role, act.event, act.date].filter(Boolean).join(', ');
};
const others = f => f.acts[0]?.others.length ? `${t('With')} ${f.acts[0].others.join(', ')}` : '';
const tool = (name, label, onclick) => el('button.b.icon', { title: label, 'aria-label': label, onclick }, icon(name));
const isRunning = id => jobs.search?.state === 'running' && jobs.search.register === id;

async function registerPage(id) {
  fill(view, el('div.page', {}, el('div.skeleton'), el('div.skeleton')));
  const data = await call('register', { register: id });
  const side = el('div.side'), about = el('div.about'), stage = el('div.stage'), strip = el('div.strip', { role: 'group', 'aria-label': t('Pages') }), place = el('span.place');
  const previous = tool('back', t('Previous page'), () => turn(-1)), next = tool('next', t('Next page'), () => turn(1));
  current = { data, side, about, strip, place, previous, next, finding: null, page: 1, guided: false, filter: 'all', names: true, moved: false, search: null };
  const viewer = current.viewer = new Viewer(stage, { el, t, onplace: f => { if (f !== current.finding) choose(f); } });
  current.look = el('button.b', { title: `${t('Go to the name')} (Z)`, onclick: () => (current.look.dataset.find ? findName() : viewer.lookNext()) }, icon('target'), el('span', {}, t('Go to the name')));
  current.toggle = el('button.b.icon', { title: t('Highlight the names'), 'aria-label': t('Highlight the names'), 'aria-pressed': 'true', onclick: () => { current.names = !current.names; showNames(); } }, icon('marker'));
  fill(view, el('div.register', {}, side, el('div.viewer', {}, about, stage, el('div.controls', {}, previous, place, next, strip, current.look, current.toggle,
    tool('minus', t('Zoom out'), () => viewer.zoom(1 / 1.4)), tool('whole', t('Whole page'), () => viewer.fit()), tool('plus', t('Zoom in'), () => viewer.zoom(1.4))))));
  fill(strip, data.page_list.map(p => el('button', { title: t('Page {number}', p), 'data-page': String(p.number), onclick: () => { current.moved = true; showPage(p.number); } },
    p.exists ? el('img', { src: `/image/${id}/${p.number}?width=120`, alt: '', loading: 'lazy' }) : el('span.none'), el('span', {}, String(p.number)))));
  current.finding = shown()[0] ?? null;
  sidePanel(); stripDots(); showPage(current.finding?.page ?? 1);
}
// New results, while a search goes on or when it ends: what the user is looking at stays there.
async function refreshResults() {
  const mine = current, data = await call('register', { register: mine.data.id });
  if (mine !== current) return;
  mine.data = data;
  mine.finding = data.results.findings.find(f => f.id === mine.finding?.id) ?? null;
  const first = shown()[0];
  if (!mine.finding && !mine.moved && first) { mine.finding = first; showPage(first.page); }
  sidePanel(); stripDots(); aboutPanel(); showNames();
}
function shown() {
  const all = current.data.results.findings;
  return current.filter === 'todo' ? all.filter(f => !f.marks.user) : all;
}
function sidePanel() {
  const { data, side } = current;
  if (current.guided) return guidedPanel();
  const groups = [['confirmed', t('Confirmed'), t('Read twice, the second time without knowing the surname')], ['similar', t('Similar readings'), t('A variant, a misreading or another family')], ['to_check', t('To check by eye'), t('Seen only once: look at the page')]];
  const findings = shown(), never = data.results.never_seen, any = data.results.findings.length > 0;
  const line = f => {
    const chosen = f.id === current.finding?.id;
    return el('li', {}, el('button', { class: f.marks.user?.mark === 'no' ? 'done-no' : '', 'aria-current': chosen ? 'true' : null, onclick: () => choose(f) },
      icon(f.status, `${f.status}-i`), el('span', {}, el('b', {}, person(f)), el('small', {}, details(f)), chosen && others(f) && el('small.others', {}, others(f)), chosen && agentNote(f, 'small'), f.marks.user && el('span', { class: `tag ${f.marks.user.mark}` }, markName(f.marks.user.mark))), el('small', {}, t('page {page}', f))));
  };
  const scroll = side.scrollTop;
  fill(side,
    el('div', {}, el('h1', {}, data.title), el('p.soft', {}, t('{pages} pages', data))),
    !data.exists && el('div.note.bad', {}, t('Folder not found: {folder}', data)),
    searchPanel(),
    any && el('div.row', {}, el('button.b.grow', { onclick: () => { current.guided = true; current.filter = 'todo'; choose(shown()[0] ?? null); } }, t('Review one at a time')),
      tool('save', t('Save the results in a file'), async () => { const path = await act('export', { register: data.id }); if (path) toast(t('Saved in {path}', { path })); }),
      tool('folder', t('Open the folder'), () => act('open_folder', { register: data.id }))),
    any && el('label.check', {}, el('input', { type: 'checkbox', checked: current.filter === 'todo', onchange: e => { current.filter = e.target.checked ? 'todo' : 'all'; sidePanel(); } }), t('Only those still to judge')),
    el('div.results', {}, groups.map(([status, title, hint]) => { const list = findings.filter(f => f.status === status); return list.length ? el('section', {}, el('h2', {}, `${title} (${list.length})`, el('span.hint', {}, hint)), el('ul', {}, list.map(line))) : null; })),
    never.length > 0 && !isRunning(data.id) && el('p.note', {}, t('Never seen: {names}. They may have been missed.', { names: never.map(n => `${n} (${t('pages')} ${data.results.pages_read[n]})`).join(', ') })));
  side.scrollTop = scroll;
}
function choose(finding) {
  current.finding = finding; current.moved = true;
  sidePanel(); showPage(finding?.page ?? current.page);
  current.side.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' });
}
function step(by) {  // the next result, in the order of the list
  const list = ['confirmed', 'similar', 'to_check'].flatMap(s => shown().filter(f => f.status === s)), at = list.findIndex(f => f.id === current.finding?.id);
  const f = list[Math.min(list.length - 1, Math.max(0, at + by))];
  if (f && f !== current.finding) choose(f);
}
function turn(by) {
  const page = current.page + by;
  if (page >= 1 && page <= current.data.page_list.length) { current.moved = true; showPage(page); }
}
const markName = mark => ({ yes: t('Right person'), no: t('Not this one'), later: t('To see again') })[mark];
async function setMark(value) {
  const f = current.finding, again = f.marks.user?.mark === value;
  const changed = await act('mark', { register: current.data.id, id: f.id, value: again ? null : value });
  if (!changed) return;
  f.marks = changed.marks;
  if (current.guided) { const list = shown(); choose(list.includes(f) ? f : list[0] ?? null); return; }
  sidePanel(); stripDots(); aboutPanel();
}
const MARKS = ['yes', 'no', 'later'];
const markButtons = () => MARKS.map((m, i) => el(`button.b.${m}`, { title: `${markName(m)} (${i + 1})`, 'aria-pressed': String(current.finding.marks.user?.mark === m), onclick: () => setMark(m) }, markName(m)));
function agentNote(f, tag = 'p') {
  const m = f.marks.agent;
  return m && el(`${tag}.soft`, {}, `${t('An AI agent says')}: ${markName(m.mark)}${m.note ? `. ${m.note}` : ''}`);
}
function guidedPanel() {
  const { side, finding: f, data } = current, left = shown().length;
  const back = el('button.b.plain', { onclick: () => { current.guided = false; current.filter = 'all'; choose(current.finding ?? data.results.findings[0] ?? null); } }, icon('back'), t('Back to the list'));
  if (!f) { fill(side, el('div', {}, back), el('div.note.good', {}, t('You have judged every result of this register.'))); return; }
  fill(side, el('div', {}, back), el('div.ask', {}, el('p.soft', {}, t('{left} still to judge, page {page}', { left, page: f.page })),
    el('h2', {}, f.acts.length ? t('{person}: is this who you are looking for?', { person: person(f) }) : t('Do you read {surname} on this page?', f)),
    el('p', {}, details(f)), others(f) && el('p', {}, others(f)), agentNote(f),
    el('p', { class: f.status === 'confirmed' ? 'note good' : 'note warn' }, { confirmed: t('Surname read twice.'), similar: t('Similar surname: compare it with the image.'), to_check: t('Seen only once: it may be a mistake.') }[f.status]),
    markButtons(), el('p.hint', {}, t('A record may continue on the next page.'))));
}
function showPage(number) {
  const { data, viewer } = current, list = data.page_list, page = list.find(p => p.number === number), url = `/image/${data.id}/`;
  if (!page) { viewer.empty(t('The images are not here.')); return; }
  current.page = number;
  viewer.show(page.exists ? `${url}${number}?width=2400` : null, `${url}${number}?width=0`, t('Page {number} of the register', page));
  for (const near of [number + 1, number - 1]) if (list[near - 1]?.exists) new Image().src = `${url}${near}?width=2400`;  // ready when the user turns the page
  current.place.textContent = `${number} / ${list.length}`; current.previous.disabled = number === 1; current.next.disabled = number === list.length;
  for (const b of current.strip.children) b.toggleAttribute('aria-current', Number(b.dataset.page) === number);
  current.strip.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'center' });
  aboutPanel(); showNames();
}
function showNames() {
  const { data, page, finding, viewer, names } = current;
  const here = data.results.findings.filter(f => f.page === page && f.places?.length);
  viewer.names(names ? here.flatMap(f => f.places.map(box => ({ box, finding: f, current: f.id === finding?.id }))) : []);
  current.toggle.setAttribute('aria-pressed', String(names)); current.toggle.disabled = !here.length;
  const { look } = current, known = here.some(f => f.id === finding?.id), missing = finding?.page === page && !known && data.page_list[page - 1]?.exists;
  const text = !missing ? t('Go to the name') : current.asking ? t('Looking for it…') : t('Find the name');
  const to = missing && SERVICE[finding.read_by[0].split(':')[0]]().to;
  if (missing) look.dataset.find = 'yes'; else delete look.dataset.find;
  look.disabled = missing ? Boolean(current.asking) : !names || !known;
  look.title = !missing ? `${text} (Z)` : to ? t('Sends this page to {recipient} once more, to ask where the name is written', { recipient: to }) : text;
  look.lastChild.textContent = text;
}
// Where a name is written, asked for one page: after a quick search, or one made without highlighting.
async function findName() {
  const mine = current, wanted = mine.finding;
  mine.asking = true; showNames();
  const found = await act('locate', { register: mine.data.id, id: wanted.id });
  mine.asking = false;
  if (mine !== current) return;
  if (found) { mine.names = true; await refreshResults(); } else showNames();
  if (mine !== current || mine.finding?.id !== wanted.id || mine.page !== wanted.page) return;
  if (found) mine.viewer.lookNext(); else if (found === false) toast(t('The name could not be found on the page: look for it by eye.'));
}
function stripDots() {
  for (const b of current.strip.children) {
    const here = current.data.results.findings.filter(f => f.page === Number(b.dataset.page));
    b.className = here.length ? (here.every(f => f.marks.user) ? 'has judged' : here.some(f => f.status === 'confirmed') ? 'has confirmed' : 'has similar') : '';
  }
}
function aboutPanel() {
  const { about, page, data, finding: f } = current;
  about.hidden = current.guided;
  if (!f || f.page !== page) {
    const here = data.results.findings.filter(x => x.page === page);
    fill(about, el('div.who', {}, el('h2', {}, t('Page {number}', { number: page })), el('p.soft', {}, here.length ? t('{found} results', { found: here.length }) : t('No result on this page'))), el('div.marks', {}, here.slice(0, 3).map(x => el('button.b', { onclick: () => choose(x) }, el('span.cutoff', {}, person(x))))));
    return;
  }
  fill(about, el('div.who', {}, el('h2', { title: person(f) }, person(f)), el('p.soft', { title: others(f) }, [details(f), others(f)].filter(Boolean).join('. '))),
    el('div.marks', {}, markButtons(), f.url?.startsWith('https://') && tool('out', t('See it on the portal'), () => act('open_website', { url: f.url }))));
}

// Search
function searchPanel() {
  const job = jobs.search, mine = job?.register === current.data.id ? `${job.started} ${job.state}` : 'none';
  if (current.search?.key !== mine) current.search = { key: mine, node: newSearchPanel() };
  return current.search.node;
}
function newSearchPanel() {
  const { data } = current, job = jobs.search;
  if (job?.state === 'running' && job.register === data.id) {
    const status = el('p', { role: 'status', id: 'searching' });
    const box = el('div.panel.stack', { id: 'search-job' }, el('h2', {}, t('Searching')), el('progress', { max: job.total, value: job.done }), status, el('div', {}, el('button.b', { onclick: () => act('cancel_search') }, t('Stop'))));
    return box;
  }
  if (!data.exists) return null;
  const names = el('input', { placeholder: 'Rossi, De Luca', autocomplete: 'off', spellcheck: false }), reader = el('select', {}, state.services.map(s => el('option', { value: s, selected: s === state.settings.service }, SERVICE[s]().name)));
  const model = el('input', { autocomplete: 'off', spellcheck: false, placeholder: t('Recommended') }), pages = el('input', { placeholder: t('All') }), limit = el('input', { type: 'number', min: 0, step: 0.1, value: state.settings.max_cost });
  const depth = el('select', {}, el('option', { value: 'full', selected: !state.settings.quick }, t('Full, with a second reading')), el('option', { value: 'quick', selected: state.settings.quick }, t('Quick, to check by eye')));
  const highlight = el('input', { type: 'checkbox', checked: state.settings.highlight, disabled: state.settings.quick });
  const plan = el('div', { 'aria-live': 'polite' }), send = el('button.b.main', { disabled: true }, icon('search'), t('Search'));
  const request = () => ({ register: data.id, surnames: names.value.split(',').map(s => s.trim()).filter(Boolean), reader: reader.value + (model.value.trim() ? `:${model.value.trim()}` : ''), pages: pages.value, quick: depth.value === 'quick', highlight: highlight.checked });
  let timer, asked = 0;
  const refresh = () => {
    send.disabled = true; clearTimeout(timer);
    timer = setTimeout(async () => {
      const mine = ++asked;
      if (!names.value.trim()) { fill(plan); return; }
      try {
        const p = await call('plan', request());
        if (mine !== asked) return;
        fill(plan, planText(p)); send.disabled = p.needs_key;
        send.lastChild.textContent = p.recipient ? t('Send {pages} pages to {recipient}', p) : t('Search in {pages} pages', p);
      } catch (e) { if (mine === asked) fill(plan, el('div.note.warn', {}, e.code === 'model_required' ? t('Write the name of an Ollama model in the options.') : e.message)); }
    }, 350);
  };
  for (const field of [names, model, pages]) field.addEventListener('input', refresh);
  reader.addEventListener('change', async () => { refresh(); showLimit(); state.settings = await act('set_settings', { service: reader.value }) ?? state.settings; });
  const keep = async changes => { refresh(); state.settings = await act('set_settings', changes) ?? state.settings; };
  depth.addEventListener('change', () => { highlight.disabled = depth.value === 'quick'; keep({ quick: depth.value === 'quick' }); });
  highlight.addEventListener('change', () => keep({ highlight: highlight.checked }));
  const limitLabel = el('label', {}, t('Spending limit (USD)'), limit), showLimit = () => { limitLabel.hidden = !state.limited.includes(reader.value); };  // a subscription has no price
  showLimit();
  const form = el('form.stack', { onsubmit: async e => {
    e.preventDefault(); if (send.disabled) return; send.disabled = true;
    const max_cost = Number(limit.value) || 0;
    if (await act('search', { ...request(), max_cost }) === undefined) { send.disabled = false; return; }
    if (max_cost !== state.settings.max_cost) state.settings = await act('set_settings', { max_cost }) ?? state.settings;
    await poll();
  } }, el('label', {}, t('Surnames'), ' ', el('small', {}, t('separated by commas')), names), el('label', {}, t('Read by'), reader), el('label', {}, t('Type of search'), depth),
    el('details', {}, el('summary', {}, t('Options')), el('div.fields', {}, el('label', {}, t('Pages'), pages), limitLabel, el('label', {}, t('Model'), model)), el('label.check', {}, highlight, t('Highlight the names on the page'))), plan, el('div', {}, send));
  const box = el('details.panel', {}, el('summary', {}, t('Search for surnames')), form);
  const deepen = () => {  // fills the form in: the user still sees the plan before sending
    const { surnames, reader: name, pages: range } = job.request, [service, ...rest] = name.split(':');
    names.value = surnames.join(', '); reader.value = service; showLimit(); model.value = rest.join(':'); pages.value = range; depth.value = 'full'; highlight.disabled = false;
    box.open = true; refresh(); box.scrollIntoView({ block: 'nearest' });
  };
  const result = job && job.register === data.id && job.state !== 'running' ? outcome(job, deepen) : null;
  box.open = !data.results.findings.length && !result;
  return el('div.stack', {}, result, box);
}
function planText(p) {
  const lines = [p.recipient ? t('{recipient} will receive the images of {pages} pages.', p) : t('The pages stay on this computer.')];
  if (p.already_read) lines.push(t('{already_read} were already read for these surnames.', p));
  if (p.subscription) lines.push(t('It uses the quota of your subscription, and pauses at {limit}%.', { limit: Math.round(p.pause_at * 100) }));
  else if (p.billed_to) lines.push(t('It will be charged to your API account, because {name} is set.', { name: p.billed_to }), !p.spending_limit && t('It does not say how much it charges, so no spending limit is possible.'));
  else if (p.usd_search !== null && p.usd_per_flagged_page === 0) lines.push(t('About {search}.', { search: usd(p.usd_search) }));
  else if (p.usd_search !== null) lines.push(t('About {search}, plus {reading} for each page to read again.', { search: usd(p.usd_search), reading: usd(p.usd_per_flagged_page) }));
  else if (p.recipient) lines.push(t('The cost of this model is unknown.'));
  if (!p.measured) lines.push(t('This model was never measured: it may miss more names.'));
  return el('div.note', { class: p.needs_key ? 'note warn' : 'note' }, p.needs_key ? [t('OpenRouter needs an API key.'), ' ', el('a', { href: '#readers' }, t('Add it'))] : lines.filter(Boolean).join(' '));
}
function outcome(job, deepen) {
  if (job.state === 'failed') return el('div.note.bad', {}, job.error);
  const r = job.result, stop = r.stopped?.code;
  const { quick } = job.request, found = quick ? t('Quick search: {to_check} results to check.', r) : t('Found: {confirmed} confirmed, {similar} similar, {to_check} to check.', r);
  if (r.complete) return el('div.note.good', {}, found, quick && r.to_check > 0 && el('div', {}, el('button.b', { onclick: deepen }, t('Read these pages again'))));
  const why = { cancelled: t('Search stopped.'), spending_limit: t('Spending limit reached.') }[stop] ?? r.stopped?.message ?? r.reason ?? '';
  return el('div.note.warn', {}, `${why} ${found} ${t('Pages not read: {unread}. Search again to continue: what was already read is not paid for twice.', r)}`);
}

// Who reads the pages
const SERVICE = {
  openrouter: () => ({ name: 'OpenRouter', text: t('Pay for what you use: about 1.40 USD for 1000 pages, plus the pages read again. You need an API key.'), url: 'https://openrouter.ai/settings/keys', to: 'OpenRouter' }),
  claude: () => ({ name: 'Claude', text: t('For those who have a Claude subscription and the Claude Code program.'), url: 'https://code.claude.com/docs/en/setup', to: 'Anthropic' }),
  codex: () => ({ name: 'Codex', text: t('For those who have a ChatGPT subscription and the Codex program.'), url: 'https://developers.openai.com/codex/cli', to: 'OpenAI' }),
  ollama: () => ({ name: 'Ollama', text: t('Models on your computer: free and private, but they need a powerful computer and were not measured.'), url: 'https://ollama.com/download', to: null }),
};
const problem = r => ({
  install: t('The program is not installed on this computer, or it is not running.'), sign_in: t('The program is installed but not signed in: open a terminal and run {command}.', { command: `“${{ claude: 'claude auth login', codex: 'codex login' }[r.service]}”` }),
  no_key: t('OpenRouter needs an API key.'), bad_key: t('OpenRouter refuses this key.'), unreachable: t('The site does not answer. Check the connection and try again.'),
  no_credit: t('The credit of this key is used up.'), no_model: t('Download a model that can read images.'), quota: t('The quota is almost used up: a search would wait for its renewal.'),
})[r.problem] ?? r.hint ?? t('Not ready.');
function readersPage() {
  const card = s => {
    const info = SERVICE[s](), chosen = state.settings.service === s, status = el('p.soft', { role: 'status' }), key = el('input', { type: 'password', autocomplete: 'off', placeholder: 'sk-or-…' });
    const tell = r => {
      const lines = [r.ready ? t('Ready.') : problem(r)];
      for (const w of r.quota ?? []) lines.push(t('Quota used: {used}%, renewed on {time}.', { used: Math.round(w.used * 100), time: time(Date.parse(w.resets_at) / 1000) }));
      if (typeof r.credit_usd === 'number') lines.push(t('Credit left: {credit}.', { credit: usd(r.credit_usd) }));
      status.className = r.ready ? 'note good' : 'note warn'; status.textContent = lines.join(' ');
    };
    const test = async button => { button.disabled = true; status.className = 'soft'; status.textContent = t('Checking…'); const r = await act('check', { service: s }); button.disabled = false; if (r) tell(r); else status.textContent = ''; };
    return el('section.service', { class: chosen ? 'service chosen' : 'service' }, el('div.row', {}, el('h2.grow', {}, info.name), chosen ? el('span.tag.confirmed', {}, t('In use')) : el('button.b', { onclick: async () => { const saved = await act('set_settings', { service: s }); if (saved) { state.settings = saved; readersPage(); } } }, t('Use this'))),
      el('p', {}, info.text, ' ', info.to ? t('The images go to {recipient}.', { recipient: info.to }) : ''),
      s === 'openrouter' && el('form.row', { onsubmit: async e => { e.preventDefault(); if (!key.value.trim()) return; const r = await act('set_key', { service: s, key: key.value }); key.value = ''; if (r) tell(r); } }, el('label.grow', {}, t('API key'), ' ', el('small', {}, t('kept only until you close the app')), key), el('button.b', {}, t('Use the key'))),
      status, el('div.row', {}, el('button.b', { onclick: e => test(e.currentTarget) }, t('Check')), el('button.b.plain', { onclick: () => act('open_website', { url: info.url }) }, s === 'openrouter' ? t('Get a key') : t('How to install it'))));
  };
  fill(view, el('div.page', {}, el('div.stack', {}, el('h1', {}, t('Who reads the pages')), el('p', {}, t('The search uses models that can read old handwriting. Choose who runs them: before each search you will see how many pages are sent, to whom and at what cost.'))), el('div.services', {}, state.services.map(card))));
}

function aboutPage() {
  const ask = el('input', { type: 'checkbox', checked: state.settings.ask_support, onchange: async e => { state.settings = await act('set_settings', { ask_support: e.target.checked }) ?? state.settings; } });
  fill(view, el('div.page', {}, el('h1', {}, 'Antenati'), el('p', {}, t('Version {version}', state)),
    state.update && el('div.note.row', {}, el('span.grow', {}, t('Version {version} is available.', state.update)), el('button.b', { onclick: () => act('open_website', { url: state.update.url }) }, t('Go to the download'))),
    el('p', {}, t('Independent and unofficial program, not connected to the Portale Antenati or the Ministry of Culture. The images remain subject to the terms of use of the portal.')),
    el('div.row', {}, link('https://gcerretani.github.io/antenati/', t('Guide')), link('https://github.com/gcerretani/antenati/issues', t('Report a problem')), link(state.support, t('Support the project'))),
    el('label.check', {}, ask, t('After a useful search, remind me that I can support the project'))));
}

// The end of a useful search: the name found, cut out of its page, and an invitation to leave a tip. Never a condition for anything.
// At most once a day, not for months after a tip, and only when the user pauses: nobody is interrupted while reading or typing.
const day = (from = 0) => { const d = new Date(Date.now() + from * 864e5); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
let lastTouch = 0, celebrating;
for (const kind of ['pointerdown', 'keydown', 'wheel']) addEventListener(kind, () => { lastTouch = Date.now(); }, { capture: true, passive: true });
const saveQuietly = async changes => { try { state.settings = await call('set_settings', changes); } catch { /* at worst it is asked once more */ } };

function celebrate(job) {
  clearTimeout(celebrating);
  const { ask_support, support_after } = state.settings;
  if (!ask_support || day() < support_after || !job.result.confirmed || !job.result.requests) return;
  const show = async () => {
    if (jobs.search !== job && jobs.search?.started !== job.started) return;  // another search has begun
    if (Date.now() - lastTouch < 4000 || $('dialog[open]')) { celebrating = setTimeout(show, 1000); return; }
    let data;
    try { data = await call('register', { register: job.register }); } catch { return; }
    const wanted = new Set(job.request.surnames), found = data.results.findings.filter(f => f.status === 'confirmed' && wanted.has(f.surname));
    const best = found.find(f => f.places.length) ?? found[0];
    if (best) supportDialog(job, best);
  };
  celebrating = setTimeout(show, 1200);
}
// The name as it is written on the page, with a little of what is around it.
function cutting(register, f) {
  const [left, top, right, bottom] = f.places[0], box = el('div.cutting', { role: 'img', 'aria-label': t('“{name}”, as written on page {page}', { name: f.written_as, page: f.page }) }), image = el('img', { alt: '', src: `/image/${register}/${f.page}?width=2400` });
  const mark = el('span'), sheet = el('div', {}, image, mark);
  image.addEventListener('load', () => {
    const { clientWidth: w, clientHeight: h } = box, scale = Math.min(1.6, w * .42 / ((right - left) * image.naturalWidth)), width = image.naturalWidth * scale, height = image.naturalHeight * scale;
    const inside = (at, size, whole) => Math.min(0, Math.max(size - whole, size / 2 - at * whole));
    Object.assign(sheet.style, { width: `${width}px`, height: `${height}px`, transform: `translate(${inside((left + right) / 2, w, width)}px, ${inside((top + bottom) / 2, h, height)}px)` });
    const px = (right - left) * .16, py = (bottom - top) * .18;
    Object.assign(mark.style, { left: `${(left - px) * 100}%`, top: `${(top - py) * 100}%`, width: `${(right - left + 2 * px) * 100}%`, height: `${(bottom - top + 2 * py) * 100}%` });
    box.classList.add('ready');
  });
  image.addEventListener('error', () => box.remove());
  box.append(sheet);
  return box;
}
function supportDialog(job, f) {
  const box = $('#dialog'), r = job.result, minutes = Math.round(r.seconds / 60);
  const open = () => { box.close(); const hash = `#register/${job.register}`; if (location.hash === hash) { const mine = current?.data.results.findings.find(x => x.id === f.id); if (mine) { current.guided = false; current.filter = 'all'; choose(mine); } } else location.hash = hash; };
  const tip = el('div.tip', {}, el('p', {}, t('Antenati is free: I make it in my spare time. If it saved you some work, you can leave me a tip.')),
    el('div.row', {}, el('button.b.thanks', { onclick: async () => {
      if (await act('open_website', { url: state.support }) === undefined) return;
      saveQuietly({ support_after: day(120) });
      fill(tip, el('p', { role: 'status' }, t('Thank you! The page to leave a tip is open in your browser.')));
    } }, icon('heart'), t('Leave a tip')), el('button.b.plain', { onclick: () => { box.close(); saveQuietly({ ask_support: false }); toast(t('I will not ask again. You can change this in "About".')); } }, t('Do not ask me again'))));
  const name = f.acts.length ? f.acts[0].people[0].name : f.written_as;
  fill(box, el('div.stack', {}, f.places.length > 0 && cutting(job.register, f),
    el('div', {}, el('h2', { id: 'dialog-title' }, r.confirmed === 1 ? t('{name} is on page {page}', { name, page: f.page }) : t('{name} is on page {page}, and there is more', { name, page: f.page })),
      el('p.soft', {}, [r.confirmed > 1 && t('{confirmed} confirmed results.', r), minutes > 1 ? t('{done} pages read in {minutes} minutes.', { done: job.done - r.unread, minutes }) : t('{done} pages read.', { done: job.done - r.unread })].filter(Boolean).join(' '))),
    el('div.row', {}, el('button.b.main', { onclick: open }, r.confirmed === 1 ? t('Look at the page') : t('Look at the results')), el('button.b.plain', { onclick: () => box.close() }, t('Close'))), tip));
  box.setAttribute('aria-labelledby', 'dialog-title');
  saveQuietly({ support_after: day(1) });
  box.showModal();
}

// Running operations. One clock for everything on screen.
let clock, before = null, seen = '';
const watchers = new Set();
const watch = update => { if (update()) watchers.add(update); };  // an update returns false when it is no longer needed
async function poll() {
  clearTimeout(clock);
  try { jobs = await call('jobs'); } catch { clock = setTimeout(poll, 3000); return; }
  const s = jobs.search, running = Object.keys(RUNNING).filter(name => jobs[name]?.state === 'running');
  if (running.join() !== Object.keys(bars).join()) menu();
  for (const name of running) bars[name].update(jobs[name]);
  for (const update of watchers) if (!update()) watchers.delete(update);
  const panel = $('#search-job');
  if (panel && s) {
    $('progress', panel).value = s.done;
    $('#searching').textContent = s.stopping ? t('Stopping: waiting for the pages already sent.') : s.waiting_until ? t('Quota almost used up: it resumes by itself on {time}.', { time: time(s.waiting_until) }) : [t('{done} of {total} pages', s), t('{found} results', s), s.cost_usd > 0 && usd(s.cost_usd)].filter(Boolean).join(', ');
  }
  const news = s ? `${s.started} ${s.found} ${s.state}` : '';
  if (s && news !== seen) {
    const ended = before === 'running' && s.state !== 'running';
    seen = news; before = s.state;
    if (current?.data.id === s.register) await refreshResults(); else if (ended) toast(t('The search is finished.'));
    if (ended && s.result) celebrate(s);
  }
  if (running.length) clock = setTimeout(poll, 400);
}

async function route() {
  const hash = location.hash || '#registers';
  place = hash;
  $('#dialog').close(); menu();
  if (!hash.startsWith('#register/')) current = null;
  try {
    if (hash.startsWith('#register/')) await registerPage(hash.slice(10));
    else await ({ '#add': addPage, '#readers': readersPage, '#about': aboutPage }[hash] ?? registersPage)();
  } catch (e) { fill(view, el('div.page', {}, el('div.note.bad', {}, e.message), el('div', {}, el('a.b', { href: '#registers' }, t('My registers'))))); }
}

const text = await (await fetch('/messages')).json();
messages = text.messages; document.documentElement.lang = text.language;
state = await call('state');
addEventListener('hashchange', route);
addEventListener('keydown', e => {
  if (!current || $('dialog[open]') || e.target.closest('input, select, summary') || e.ctrlKey || e.altKey || e.metaKey) return;
  const mark = MARKS[Number(e.key) - 1];
  if (mark && current.finding && (current.guided || current.finding.page === current.page)) setMark(mark);
  else if (e.key === 'ArrowLeft') turn(-1);
  else if (e.key === 'ArrowRight') turn(1);
  else if (e.key === 'ArrowUp') step(-1);
  else if (e.key === 'ArrowDown') step(1);
  else if (e.key.toLowerCase() === 'z' && !current.look.dataset.find) current.look.click();  // a key never sends a page
  else return;
  e.preventDefault();
});
await route(); await poll();
setTimeout(async () => { state = await act('state') ?? state; menu(); }, 6000);  // the answer about new versions arrives later

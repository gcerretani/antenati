// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The end of a useful search: the name found, cut out of its page, and an invitation to leave a tip. Never a condition for anything.
// At most once a day, not for months after a tip, and only when the user pauses: nobody is interrupted while reading or typing.
import { $, el, fill, icon } from './dom.js';
import { t, tn } from './text.js';
import { act, call } from './api.js';
import { toast } from './widgets.js';
import { app } from './state.js';
import { openRegister } from './registers.js';

const DAY = 864e5;
const PAUSE = 1200;  // milliseconds without touching anything: enough not to catch a click or a key meant for something else
const day = (from = 0) => new Date(Date.now() + from * DAY).toLocaleDateString('sv');  // as 2026-12-31
let lastTouch = 0, waiting;
for (const kind of ['pointerdown', 'keydown', 'wheel']) addEventListener(kind, () => { lastTouch = Date.now(); }, { capture: true, passive: true });
const saveQuietly = async changes => { try { app.state.settings = await call('set_settings', changes); } catch { /* at worst it is asked once more */ } };

/** `jobs` are the searches that have just ended, one for each register. */
export function inviteToSupport(jobs) {
  clearTimeout(waiting);
  const job = jobs.reduce((a, b) => b.result.confirmed > a.result.confirmed ? b : a);  // the register where most was found
  const { ask_support, support_after } = app.state.settings;
  if (jobs.some(j => j.result.stopped) || jobs.at(-1).left.length) return;  // it is not finished: what matters is to continue
  if (!ask_support || day() < support_after || !job.result.confirmed || !jobs.some(j => j.result.requests)) return;
  const show = async () => {
    if (app.jobs.search?.started !== jobs.at(-1).started) return;  // another search has begun
    if (Date.now() - lastTouch < PAUSE || $('dialog[open], .menu[open]')) { waiting = setTimeout(show, 200); return; }
    let register;
    try { register = await call('register', { register: job.register }); } catch { return; }
    const wanted = new Set(job.request.surnames), found = register.results.findings.filter(f => f.status === 'confirmed' && wanted.has(f.surname));
    const best = found.find(f => f.places.length) ?? found[0];
    if (best) showDialog(jobs, job, best);
  };
  show();
}

// The name as it is written on the page, with a little of what is around it.
function cutting(register, f) {
  const [left, top, right, bottom] = f.places[0], image = el('img', { alt: '', src: `/image/${register}/${f.page}?width=2400` });
  const mark = el('span'), sheet = el('div', {}, image, mark);
  const box = el('div.cutting', { role: 'img', 'aria-label': t('“{name}”, as written on page {page}', { name: f.written_as, page: f.page }) }, sheet);
  image.addEventListener('load', () => {
    const { clientWidth: w, clientHeight: h } = box, scale = Math.min(1.6, w * .42 / ((right - left) * image.naturalWidth));
    const width = image.naturalWidth * scale, height = image.naturalHeight * scale, px = (right - left) * .16, py = (bottom - top) * .18;
    const inside = (at, size, whole) => Math.min(0, Math.max(size - whole, size / 2 - at * whole));
    Object.assign(sheet.style, { width: `${width}px`, height: `${height}px`, transform: `translate(${inside((left + right) / 2, w, width)}px, ${inside((top + bottom) / 2, h, height)}px)` });
    Object.assign(mark.style, { left: `${(left - px) * 100}%`, top: `${(top - py) * 100}%`, width: `${(right - left + 2 * px) * 100}%`, height: `${(bottom - top + 2 * py) * 100}%` });
    box.classList.add('ready');
  });
  image.addEventListener('error', () => box.remove());
  return box;
}

function showDialog(jobs, job, f) {
  const box = $('#dialog'), sum = of => jobs.reduce((total, j) => total + of(j), 0);
  const confirmed = sum(j => j.result.confirmed), minutes = Math.round(sum(j => j.result.seconds) / 60), read = sum(j => j.done - j.result.unread);
  const name = f.acts[0]?.people[0]?.name ?? f.written_as;
  const tip = el('div.tip', {}, el('p', {}, t('Antenati is free: I make it in my spare time. If it saved you some work, you can leave me a tip.')),
    el('div.row', {}, el('button.b.thanks', { type: 'button', onclick: async () => {
      if (await act('open_website', { url: app.state.support }) === undefined) return;
      saveQuietly({ support_after: day(120) });
      fill(tip, el('p', { role: 'status' }, t('Thank you! The page to leave a tip is open in your browser.')));
    } }, icon('heart'), t('Leave a tip')),
    el('button.b.plain.small', { type: 'button', onclick: () => { box.close(); saveQuietly({ ask_support: false }); toast(t('I will not ask again. You can change this in "About".')); } }, t('Do not ask me again'))));
  fill(box, el('div.stack', {}, f.places.length > 0 && cutting(job.register, f),
    el('div', {}, el('h2', { id: 'dialog-title' }, t('We read {name} on page {page}', { name, page: f.page })),
      el('p.soft', {}, [confirmed > 1 && t('And there is more: {count} names read twice in all.', { count: confirmed }), minutes > 1 ? t('{done} pages read in {minutes} minutes.', { done: read, minutes }) : tn(read, '{count} page read.', '{count} pages read.')].filter(Boolean).join(' '))),
    el('div.row', {}, el('button.b.main', { type: 'button', onclick: () => { box.close(); openRegister(job.register, f.id); } }, t('Look if it is right')), el('button.b.plain', { type: 'button', onclick: () => box.close() }, t('Close'))), tip));
  box.setAttribute('aria-labelledby', 'dialog-title');
  saveQuietly({ support_after: day(1) });
  box.showModal();
}

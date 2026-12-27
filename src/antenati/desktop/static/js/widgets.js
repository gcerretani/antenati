// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Pieces used by more than one screen.
import { $, el, fill, icon } from './dom.js';
import { t, tn } from './text.js';
import { openWebsite } from './api.js';

/** A button with only an icon: its name is read aloud and shown when the mouse is over it. */
export const iconButton = (name, label, onclick, more = {}) => el('button.b.icon', { type: 'button', title: label, 'aria-label': label, onclick, ...more }, icon(name));
export const link = (url, text) => el('a', { href: url, onclick: e => { e.preventDefault(); openWebsite(url); } }, text);
export const skeleton = () => el('div.page', { 'aria-busy': 'true' }, el('div.skeleton'), el('div.skeleton'));

/** A short message in a corner, perhaps with a button. `lasting` keeps it until it is closed. */
let hiding;
export function closeToast() {
  clearTimeout(hiding);
  $('#toast').classList.remove('on');
  hiding = setTimeout(() => fill($('#toast')), 300);
}
export function toast(text, action = null, { lasting = false } = {}) {
  const box = $('#toast');
  clearTimeout(hiding);
  fill(box, el('span', {}, text),
    action && el('button', { type: 'button', onclick: () => { closeToast(); action.run(); } }, action.label),
    (action || lasting) && el('button', { type: 'button', 'aria-label': t('Close'), onclick: closeToast }, icon('remove')));
  box.classList.add('on');
  // It waits for those who are reading it or about to press its button.
  const wait = () => clearTimeout(hiding), go = () => { wait(); if (!lasting && box.classList.contains('on')) hiding = setTimeout(closeToast, action ? 10000 : 6000); };
  Object.assign(box, { onpointerenter: wait, onpointerleave: go });
  box.querySelectorAll('button').forEach(b => { b.addEventListener('focus', wait); b.addEventListener('blur', go); });
  go();
}

/** Say something to those who use a screen reader, without showing it. */
export function announce(text) { $('#live').textContent = text; }

/** A question in the middle of the window. The answer is true only if the user presses the main button. */
export function ask({ title, body, yes, danger = false }) {
  const box = $('#dialog');
  return new Promise(answer => {
    let agreed = false;
    fill(box, el('form.stack', { method: 'dialog', onsubmit: () => { agreed = true; } },
      el('h2', { id: 'dialog-title' }, title), body,
      el('div.row.end', {}, el('button.b', { type: 'button', autofocus: danger, onclick: () => box.close() }, t('Cancel')), el(danger ? 'button.b.danger' : 'button.b.main', {}, yes))));
    box.setAttribute('aria-labelledby', 'dialog-title');
    box.addEventListener('close', () => answer(agreed), { once: true });
    box.showModal();
  });
}

/** Something to read in the middle of the window. Escape closes it. */
export function tell(title, body) {
  const box = $('#dialog');
  fill(box, el('form.stack', { method: 'dialog' }, el('h2', { id: 'dialog-title' }, title), body, el('div.row.end', {}, el('button.b.main', {}, t('Close')))));
  box.setAttribute('aria-labelledby', 'dialog-title');
  box.showModal();
}

/** A button that opens a list of commands: [{ icon, text, run, disabled }]. */
export function menuButton(label, items) {
  const menu = el('details.menu', {
    onkeydown: e => { if (e.key === 'Escape' && menu.open) { e.stopPropagation(); menu.open = false; $('summary', menu).focus(); } },
    onfocusout: e => { if (!menu.contains(e.relatedTarget)) menu.open = false; },
  }, el('summary.b.icon', { title: label, 'aria-label': label }, icon('more')),
    el('div', {}, items.filter(Boolean).map(i => el('button', { type: 'button', disabled: Boolean(i.disabled), onclick: () => { menu.open = false; $('summary', menu).focus(); i.run(); } }, icon(i.icon), i.text))));
  return menu;
}

// Only after some pages, when it begins to be reliable; not while waiting for the quota to be renewed.
function timeLeft(job) {
  const spent = Date.now() / 1000 - job.started, left = spent / job.done * (job.total - job.done);
  if (job.done < 3 || spent < 5 || job.done === job.total || job.waiting_until) return '';
  return left < 60 ? t('less than a minute left') : left < 5400 ? tn(Math.round(left / 60), 'about {count} minute left', 'about {count} minutes left') : tn(Math.round(left / 3600), 'about {count} hour left', 'about {count} hours left');
}

/** A progress bar with its text. `name` is for those who do not see it; `update` takes a job as sent by Python. */
export function progress(job, name) {
  const bar = el('progress', { 'aria-label': name, max: 1, value: 0 }), text = el('span');
  const update = j => {
    if (j.total) { bar.max = j.total; bar.value = j.done; } else bar.removeAttribute('value');
    text.textContent = j.stopping ? t('Stopping…') : j.total ? [t('{done} of {total} pages', j), timeLeft(j)].filter(Boolean).join(', ') : t('Getting ready…');
  };
  update(job);
  return { bar, text, update };
}

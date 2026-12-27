// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The menu on the left, with the bars of what is running: they are visible, and can be stopped, from every screen.
import { $, el, fill, icon } from './dom.js';
import { t } from './text.js';
import { openWebsite } from './api.js';
import { progress } from './widgets.js';
import { app, cancel, isRunning, onJob } from './state.js';

const bars = {};  // kept and updated in place

function bar(name) {
  if (!isRunning(name)) { delete bars[name]; return null; }
  if (!bars[name]) {
    const parts = progress(app.jobs[name]), title = name === 'download' ? t('Downloading') : t('Searching');
    const stop = el('button.b', { type: 'button', 'aria-label': `${t('Stop')}: ${title}`, onclick: () => { stop.disabled = true; cancel(name); } }, icon('stop'), t('Stop'));
    const where = name === 'search' ? el('a', { href: `#register/${app.jobs.search.register}` }, title) : el('a', { href: '#add' }, title);
    bars[name] = { update: job => { parts.update(job); stop.disabled = job.stopping; }, node: el('div.work', {}, where, parts.bar, parts.text, stop) };
  }
  return bars[name].node;
}

export function drawMenu() {
  const place = location.hash || '#registers', { update, support } = app.state;
  const item = (hash, name, text) => {
    const here = place === hash || (hash === '#registers' && place.startsWith('#register/'));
    return el('a', { href: hash, 'aria-current': here ? 'page' : null }, icon(name), el('span', {}, text));
  };
  fill($('#menu'),
    el('div.name', {}, 'Antenati'),
    item('#registers', 'registers', t('My registers')), item('#add', 'add', t('Add a register')), item('#readers', 'reader', t('Who reads the pages')),
    bar('download'), bar('search'),
    el('div.end', {},
      update && el('a', { href: '#about' }, icon('download'), el('span', {}, t('New version {version}', update))),
      item('#about', 'about', t('About')),
      el('a', { href: support, onclick: e => { e.preventDefault(); openWebsite(support); } }, icon('heart'), el('span', {}, t('Support the project')))));
}

onJob((name, job) => {
  if (Boolean(bars[name]) !== isRunning(name)) drawMenu();
  bars[name]?.update(job);
});

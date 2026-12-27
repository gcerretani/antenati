// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The menu on the left, with the bars of what is running: they are visible, and can be stopped, from every screen.
import { $, el, fill, icon } from './dom.js';
import { t, tn } from './text.js';
import { openWebsite } from './api.js';
import { progress } from './widgets.js';
import { app, cancel, isRunning, onJob } from './state.js';

const bars = {};  // kept and updated in place

function bar(name) {
  if (!isRunning(name)) { delete bars[name]; return null; }
  if (!bars[name]) {
    const title = name === 'download' ? t('Downloading') : t('Searching'), parts = progress(app.jobs[name], title);
    const stop = el('button.b', { type: 'button', 'aria-label': `${t('Stop')}: ${title}`, onclick: () => { stop.ariaDisabled = 'true'; cancel(name); } }, icon('stop'), t('Stop'));
    const turn = el('span.turn'), what = el('span.what'), queue = el('details');
    const where = name === 'search' ? el('a', { href: `#register/${app.jobs.search.register}` }, title) : el('a', { href: '#add' }, title);
    const node = el('div.work', {}, where, what, turn, parts.bar, parts.text, queue, stop);
    bars[name] = { node, update: job => {
      const now = app.jobs[name], many = now.batch.of > 1;
      requestAnimationFrame(() => { node.hidden = !many && Boolean($('#view [data-running]')); });  // the screen already shows it
      parts.update(job); stop.ariaDisabled = String(job.stopping); turn.hidden = !many;
      if (many) turn.textContent = t('Register {at} of {of}', now.batch);
      what.textContent = name === 'search' ? `${job.request.surnames.join(', ')}: ${job.title}` : job.title;
      const waiting = now.waiting.map(w => w.title);
      queue.hidden = !waiting.length;
      if (queue.dataset.count !== String(waiting.length)) { queue.dataset.count = String(waiting.length); fill(queue, el('summary', {}, tn(waiting.length, 'Then {count} register', 'Then {count} registers')), el('ul', {}, waiting.map(w => el('li', {}, w)))); }
      if (name === 'search') where.href = `#register/${job.register}`;
    } };
    bars[name].update(app.jobs[name]);
  }
  return bars[name].node;
}

export function drawMenu() {
  const place = location.hash || '#registers', { update, support } = app.state;
  const item = (hash, name, text) => {
    const here = place === hash || (hash === '#registers' && /^#(register\/|search)/.test(place)) || (hash !== '#registers' && place.startsWith(`${hash}/`));
    return el('a', { href: hash, 'aria-current': here ? 'page' : null }, icon(name), el('span', {}, text));
  };
  fill($('#menu'),
    el('div.name', {}, 'Antenati'),
    item('#registers', 'registers', t('My registers')), item('#surnames', 'person', t('Surnames')), item('#add', 'add', t('Add a register')), item('#readers', 'reader', t('Who reads the pages')),
    bar('download'), bar('search'),
    el('div.end', {},
      update && el('a', { href: '#about' }, icon('download'), el('span', {}, t('New version {version}', update))),
      item('#help', 'help', t('Guide')),
      item('#about', 'about', t('About')),
      el('a', { href: support, onclick: e => { e.preventDefault(); openWebsite(support); } }, icon('heart'), el('span', {}, t('Support the project')))));
}

onJob((name, job, change) => {
  if (Boolean(bars[name]) !== isRunning(name)) drawMenu();
  if (change !== 'ended') bars[name]?.update(job);
});

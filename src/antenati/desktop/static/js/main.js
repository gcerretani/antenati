// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Where everything starts: which screen is shown for each address, and what every screen shares.
import { $, el, fill } from './dom.js';
import { loadMessages, t } from './text.js';
import { explain } from './api.js';
import { toast } from './widgets.js';
import { app, onJob, poll, refreshState } from './state.js';
import { drawMenu } from './menu.js';
import { inviteToSupport } from './support.js';
import { RegistersScreen } from './screens/registers.js';
import { AddScreen } from './screens/add.js';
import { ReadersScreen } from './screens/readers.js';
import { AboutScreen } from './screens/about.js';
import { RegisterScreen } from './register/register.js';

// The part of the address after "#" says what is on screen: "#register/ID" opens a register. The Back button works by itself.
const SCREENS = { registers: RegistersScreen, add: AddScreen, readers: ReadersScreen, about: AboutScreen, register: RegisterScreen };
let screen = null;

async function route() {
  const [name, argument, finding] = location.hash.slice(1).split('/'), first = !screen;
  screen?.close();
  const mine = screen = new (SCREENS[name] ?? RegistersScreen)();
  $('#dialog').close();
  drawMenu();
  try { await mine.open(argument, finding && decodeURIComponent(finding)); } catch (error) {
    if (mine !== screen) return;
    fill(mine.view, el('div.page', {}, el('h1', { tabindex: -1 }, t('This screen cannot be opened')), el('div.note.bad', {}, explain(error)), el('div', {}, el('a.b', { href: '#registers' }, t('My registers')))));
  }
  if (mine !== screen) return;  // the user went elsewhere in the meantime
  document.title = mine.title === 'Antenati' ? 'Antenati' : `${mine.title} · Antenati`;
  if (!first && !mine.view.contains(document.activeElement)) ($('h1', mine.view) ?? mine.view).focus({ preventScroll: true });
}

onJob(async (name, job, change) => {
  const shown = await screen.jobChanged(name, job, change);
  if (change !== 'ended') return;
  if (name === 'search' && job.result) inviteToSupport(job);
  if (shown) return;  // the screen has already told it
  const open = job.register && { label: t('Open the register'), run: () => { location.hash = `#register/${job.register}`; } };
  const text = name === 'search' ? t('The search is finished.') : job.state === 'done' && !job.failed ? t('The register is on your computer.') : job.error ? explain(job.error) : t('The download is not complete.');
  toast(text, open || { label: t('Add a register'), run: () => { location.hash = '#add'; } }, { lasting: true });
});

addEventListener('keydown', event => {
  if (event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey || $('dialog[open]') || event.target.closest('input, select, summary, #menu, #toast')) return;
  if (screen.keyPressed(event)) event.preventDefault();
});

await loadMessages();
await refreshState();
addEventListener('hashchange', route);
await route();
await poll();
setTimeout(async () => { await refreshState(); drawMenu(); }, 6000);  // the answer about new versions arrives later

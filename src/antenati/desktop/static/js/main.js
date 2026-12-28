// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Where everything starts: which screen is shown for each address, and what every screen shares.
import { $, el, fill } from './dom.js';
import { loadMessages, t, tn } from './text.js';
import { explain } from './api.js';
import { closeToast, toast } from './widgets.js';
import { app, onJob, poll, refreshState } from './state.js';
import { drawMenu } from './menu.js';
import { goTo } from './registers.js';
import { readiness } from './services.js';
import { showKeys } from './shortcuts.js';
import { inviteToSupport } from './support.js';
import { RegistersScreen } from './screens/registers.js';
import { SurnamesScreen } from './screens/surnames.js';
import { SearchScreen } from './screens/search.js';
import { AddScreen } from './screens/add.js';
import { ReadersScreen } from './screens/readers.js';
import { AboutScreen } from './screens/about.js';
import { HelpScreen } from './screens/help.js';
import { RegisterScreen } from './register/register.js';

// The part of the address after "#" says what is on screen: "#register/ID" opens a register. The Back button works by itself.
const SCREENS = { registers: RegistersScreen, surnames: SurnamesScreen, search: SearchScreen, add: AddScreen, readers: ReadersScreen, about: AboutScreen, help: HelpScreen, register: RegisterScreen };
let screen = null;
let opening = null, looking = false;  // the screen that is arriving, and whether the user will write in its field
let offered = null;  // the message in the corner about a job that ended: which job, and where it leads

async function route() {
  const [name, argument, finding] = location.hash.slice(1).split('/'), first = !screen;
  screen?.close();
  const mine = screen = new (SCREENS[name] ?? RegistersScreen)();
  $('#dialog').close();
  drawMenu();
  try { await mine.open(argument && decodeURIComponent(argument), finding && decodeURIComponent(finding)); } catch (error) {
    if (mine !== screen) return;
    fill(mine.view, el('div.page', {}, el('h1', { tabindex: -1 }, t('This screen cannot be opened')), el('div.note.bad', {}, explain(error)), el('div', {}, el('a.b', { href: '#registers' }, t('My registers')))));
  }
  if (mine !== screen) return;  // the user went elsewhere in the meantime
  if (offered?.hash && location.hash.startsWith(offered.hash)) forget();  // the user got there by another way
  document.title = mine.title === 'Antenati' ? 'Antenati' : `${mine.title} · Antenati`;
  if (!first && (mine.view === document.activeElement || !mine.view.contains(document.activeElement))) ($('h1', mine.view) ?? mine.view).focus({ preventScroll: true });
}

function forget() { closeToast(); offered = null; }

onJob(async (name, job, change, ended) => {
  if (change !== 'ended' && offered?.name === name) forget();  // another one has begun
  const shown = await screen.jobChanged(name, job, change, ended);
  if (!ended) return;  // more to come
  const searches = name === 'search' ? ended.filter(j => j.result) : [];
  if (searches.length) inviteToSupport(searches);
  if (shown) return;  // the screen has already told it
  const [text, label, hash] = ended.length > 1 || job.left.length ? endOfMany(name, ended) : endOfOne(name, job);
  offered = { name, hash: typeof hash === 'string' ? hash : null };
  toast(text, { label, run: () => (typeof hash === 'function' ? hash() : goTo(hash)) }, { lasting: true });
});

function endOfOne(name, job) {
  const text = name === 'search' ? howItEnded(job) : job.state === 'done' && !job.failed ? t('The register is on your computer.') : job.error ? explain(job.error) : t('The download is not complete.');
  return job.register ? [text, t('Open the register'), `#register/${job.register}`] : [text, t('Add a register'), '#add'];
}

const howItEnded = job => job.error ? explain(job.error) : job.result.stopped ? t('The search has stopped.') : job.result.unread ? t('The search is finished, but some pages could not be read.') : t('The search is finished.');

function endOfMany(name, jobs) {
  const count = jobs.length;
  if (name === 'download') {
    const whole = jobs.filter(j => j.state === 'done' && !j.failed).length;
    return [whole === count ? t('{count} registers are on your computer.', { count }) : t('{whole} of {count} registers are complete.', { whole, count }), t('My registers'), '#registers'];
  }
  const found = jobs.reduce((sum, j) => sum + j.found, 0), last = jobs.at(-1), wrong = jobs.find(j => j.error) ?? jobs.find(j => j.result?.unread) ?? last;
  if (last.left.length && !last.error) {
    // The one that was stopped is not finished either.
    const rest = [...last.result?.complete ? [] : [last.register], ...last.left], all = count + last.left.length;
    const goOn = () => { app.selection = new Set(rest); app.drafts.set('many', { ...last.request }); goTo('#search'); };
    const read = jobs.reduce((sum, j) => sum + j.done - (j.result?.unread ?? 0), 0);
    return [`${t('Stopped at register {at} of {all}.', { at: count, all })} ${tn(read, '{count} page read', '{count} pages read')}, ${tn(found, '{count} result', '{count} results')}.`, t('Continue'), goOn];
  }
  const text = [wrong.error && `${wrong.title}:`, howItEnded(wrong), `${tn(count, '{count} register', '{count} registers')}, ${tn(found, '{count} result', '{count} results')}.`].filter(Boolean);
  return [text.join(' '), t('See them'), `#surnames/${encodeURIComponent(last.request.surnames[0])}`];
}

const WRITING = 'input:not([type=checkbox], [type=radio])';  // where every key is for the text
addEventListener('keydown', event => {
  if (looking) return;
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z' && !$('dialog[open]') && !event.target.closest(WRITING) && screen.undo) { event.preventDefault(); screen.undo(); return; }
  if (event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey || $('dialog[open]') || event.target.closest(`${WRITING}, select, #menu, #toast`)) return;
  if ([' ', 'Enter'].includes(event.key) && event.target.closest('input, summary')) return;  // they press it
  if (event.key.length === 1 && !app.state.settings.shortcuts) return;  // those who dictate or press keys by mistake can turn them off
  if (screen.keyPressed(event)) event.preventDefault();
  else if (event.key === '?') showKeys();
  else if (event.key.toLowerCase() === 'n') goTo('#add');
  else if (event.key === '/') { event.preventDefault(); lookForRegister(); }
});

async function lookForRegister() {
  if (!(screen instanceof RegistersScreen)) {
    looking = true;
    location.hash = '#registers';
    await new Promise(done => addEventListener('hashchange', done, { once: true }));
    await opening;
    looking = false;
  }
  $('input[type=search]', $('#view'))?.focus();
}

await loadMessages();
await refreshState();
addEventListener('hashchange', () => { opening = route(); });
readiness(app.state.settings.service);  // it takes some seconds: with luck it is known before the user needs it
await route();
await poll();
setTimeout(async () => { await refreshState(); drawMenu(); }, 6000);  // the answer about new versions arrives later

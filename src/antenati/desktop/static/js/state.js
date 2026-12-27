// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// What the whole page knows, and what is running in the background.
import { act, call } from './api.js';

/**
 * app.state: version, settings, services… as answered by Api.state in Python.
 * app.jobs: the running or last download and search, as answered by Api.jobs, with those that wait after them.
 * app.outcomes: for each register, the last search that ended since the app was opened.
 * app.selection: the registers chosen in the list, by ID.
 * app.drafts: for each register, what was written in the search form, so that leaving the page does not lose it.
 */
export const app = { state: null, jobs: { download: null, search: null }, drafts: new Map(), outcomes: new Map(), selection: new Set(), lastRegister: null };

export async function saveSettings(changes) {
  app.state.settings = await act('set_settings', changes) ?? app.state.settings;
}
export async function refreshState() { app.state = await act('state') ?? app.state; }

export const isRunning = (name, register = null) => app.jobs[name]?.state === 'running' && (!register || app.jobs[name].register === register);
export const isWaiting = (name, register) => Boolean(app.jobs[name]?.waiting.some(w => w.register === register));
export const cancel = name => act(name === 'download' ? 'cancel_download' : 'cancel_search');

// Python cannot call the page, so while something runs the page asks how it goes, a few times a second: one clock, and
// one answer for every bar on screen, so that they never disagree. It is what `after()` does in tkinter.
const listeners = new Set();
const NAMES = ['download', 'search'];
const told = {};  // when the last job whose end was told had started: the later ones are still to be told
const found = {};  // how many results the running job had the last time
const batch = { download: [], search: [] };  // the jobs that ended since the queue was last empty
let clock;

/**
 * `listener(name, job, change, ended)` is called while a job runs: change is 'progress', 'found' for new results, or 'ended'.
 * When the last of a queue ends, and only then, `ended` has all the jobs of the queue.
 */
export function onJob(listener) { listeners.add(listener); }

export async function poll() {
  clearTimeout(clock);
  const first = !Object.keys(told).length;
  let answer;
  try { answer = await call('jobs', { since: first ? 1e12 : Math.min(...NAMES.map(n => told[n])) }); } catch { clock = setTimeout(poll, 3000); return; }
  const { ended, ...jobs } = answer;
  app.jobs = jobs;
  const tell = async (...what) => { for (const listener of listeners) await listener(...what); };
  for (const name of NAMES) {
    const now = jobs[name], running = now?.state === 'running';
    // What ended before the page was loaded is not news.
    if (first) told[name] = !now ? Date.now() / 1000 - 1 : running ? now.started - .0005 : now.started;
    const over = ended[name].filter(j => j.started > told[name]);
    for (const [i, job] of over.entries()) {
      told[name] = job.started;
      if (name === 'search') app.outcomes.set(job.register, job);
      if (job.batch.at === 1) batch[name] = [];
      batch[name].push(job);
      await tell(name, job, 'ended', !running && i === over.length - 1 ? batch[name] : null);
    }
    if (running) {
      const more = found[name]?.started === now.started && found[name].count !== now.found;
      found[name] = { started: now.started, count: now.found };
      await tell(name, now, more ? 'found' : 'progress', null);
    }
  }
  if (isRunning('download') || isRunning('search')) clock = setTimeout(poll, 400);
}

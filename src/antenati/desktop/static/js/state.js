// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// What the whole page knows, and what is running in the background.
import { act, call } from './api.js';

/**
 * app.state: version, settings, services… as answered by Api.state in Python.
 * app.jobs: the running or last download and search, as answered by Api.jobs.
 * app.drafts: for each register, what was written in the search form, so that leaving the page does not lose it.
 */
export const app = { state: null, jobs: { download: null, search: null }, drafts: new Map(), lastRegister: null };

export async function saveSettings(changes) {
  app.state.settings = await act('set_settings', changes) ?? app.state.settings;
}
export async function refreshState() { app.state = await act('state') ?? app.state; }

export const isRunning = (name, register = null) => app.jobs[name]?.state === 'running' && (!register || app.jobs[name].register === register);
export const cancel = name => act(name === 'download' ? 'cancel_download' : 'cancel_search');

// Python cannot call the page, so while something runs the page asks how it goes, a few times a second: one clock, and
// one answer for every bar on screen, so that they never disagree. It is what `after()` does in tkinter.
const listeners = new Set();
const before = {};
let clock, firstTime = true;

/** `listener(name, job, change)` is called while a job runs: change is 'progress', 'found' for new results, or 'ended'. */
export function onJob(listener) { listeners.add(listener); }

export async function poll() {
  clearTimeout(clock);
  try { app.jobs = await call('jobs'); } catch { clock = setTimeout(poll, 3000); return; }
  for (const [name, job] of Object.entries(app.jobs)) {
    if (!job) continue;
    const old = before[name]?.started === job.started ? before[name] : null;
    before[name] = { started: job.started, state: job.state, found: job.found };
    if ((old || firstTime) && (old ?? job).state !== 'running') continue;  // already told, or ended before the page was loaded
    const change = job.state !== 'running' ? 'ended' : old && old.found !== job.found ? 'found' : 'progress';
    for (const listener of listeners) await listener(name, job, change);
  }
  firstTime = false;
  if (isRunning('download') || isRunning('search')) clock = setTimeout(poll, 400);
}

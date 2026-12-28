// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The services that read the pages: what they are called, whether they are ready, and the API key.
import { el, fill } from './dom.js';
import { t, time, usd } from './text.js';
import { act, call, explain } from './api.js';
import { app, refreshState } from './state.js';

export const SERVICES = {
  claude: () => ({ name: 'Claude', to: 'Anthropic (Claude)', text: t('For those who have a Claude subscription. It uses the Claude Code program. In our tests it read best.'), install: 'https://code.claude.com/docs/en/setup' }),
  codex: () => ({ name: 'Codex', to: 'OpenAI (Codex)', text: t('For those who have a ChatGPT subscription. It uses the Codex program.'), install: 'https://developers.openai.com/codex/cli' }),
  openrouter: () => ({ name: 'OpenRouter', to: 'OpenRouter', text: t('Pay for what you use: about 1.40 USD for 1000 pages, plus the pages read again. Nothing to install, but you need an API key.'), install: null }),
  ollama: () => ({ name: 'Ollama', to: null, text: t('Models on your computer: free and private, but they need a powerful computer and were not measured.'), install: 'https://ollama.com/download' }),
};

/** What is shown while a service is checked. After a while it says why, and what can be done in the meantime. */
export function checking(service) {
  const text = el('span', {}, t('Checking that {name} can be used…', SERVICES[service]()));
  setTimeout(() => { if (text.isConnected) text.textContent = t('{name} is slow to answer. You can go on: the search will say if something is missing.', SERVICES[service]()); }, 12000);
  return el('span.checking', {}, el('span.spinner'), text);
}

// Checking takes some seconds, so the answer is kept until the user asks again.
const answers = new Map();
/** Whether a service can be used now: a promise of { ready, problem, quota, credit_usd }. Nothing is sent. */
export function readiness(service, { again = false } = {}) {
  if (again || !answers.has(service)) {
    const answer = call('check', { service }).catch(error => ({ ready: false, problem: 'error', error }));
    answers.set(service, answer);
    answer.then(r => { if (r.error) answers.delete(service); });
  }
  return answers.get(service);
}

export const problemText = r => ({
  install: () => t('The program is not installed on this computer, or it is not running.'),
  sign_in: () => app.state.can_sign_in ? t('The program is installed but not connected to your account.') : t('The program is installed but not signed in: open a terminal and run {command}.', { command: `“${{ claude: 'claude auth login', codex: 'codex login' }[r.service]}”` }),
  no_key: () => t('OpenRouter needs an API key.'),
  bad_key: () => t('OpenRouter refuses this key.'),
  unreachable: () => t('The site does not answer. Check the connection and try again.'),
  no_credit: () => t('The credit of this key is used up.'),
  no_model: () => t('Download a model that can read images.'),
  quota: () => t('The quota is almost used up: a search would wait for its renewal.'),
  error: () => explain(r.error),
})[r.problem]?.() ?? t('Not ready.');

export function readinessText(r) {
  const lines = [r.ready ? t('Ready.') : problemText(r)];
  for (const w of r.quota ?? []) lines.push(t('Quota used: {used}%, renewed on {time}.', { used: Math.round(w.used * 100), time: time(w.resets_at) }));
  if (typeof r.credit_usd === 'number') lines.push(t('Credit left: {credit}.', { credit: usd(r.credit_usd) }));
  return lines.join(' ');
}

/** The form for the OpenRouter key. `done` runs when the key works. It is used here and inside the search form. */
export function keyForm(done) {
  const key = el('input', { type: 'password', autocomplete: 'off', placeholder: 'sk-or-…' }), remember = el('input', { type: 'checkbox' }), problem = el('p', { id: 'wrong-key', role: 'alert', hidden: true });
  key.setAttribute('aria-describedby', 'wrong-key');
  const send = el('button.b', { type: 'button', onclick: async () => {
    if (send.ariaDisabled === 'true') return;
    if (!key.value.trim()) { key.focus(); return; }
    send.ariaDisabled = 'true';
    let state;
    try { state = await call('set_key', { service: 'openrouter', key: key.value, remember: remember.checked }); } catch (error) { state = { problem: 'error', error }; }
    send.ariaDisabled = 'false';
    const refused = ['bad_key', 'error'].includes(state.problem);  // with any other problem the key was accepted
    problem.hidden = !refused;
    key.setAttribute('aria-invalid', String(refused));
    if (refused) { fill(problem, problemText(state)); return; }
    answers.set('openrouter', Promise.resolve(state));
    await refreshState();
    done();
  } }, t('Use the key'));
  key.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); send.click(); } });
  return el('div.stack.key', {}, el('p.hint', {}, t('An API key is a password that OpenRouter gives you, after you register and add some credit: it lets this app use your account.')), el('div.row.fields-end', {}, el('label.grow', {}, t('API key'), key), send),
    el('label.check', {}, remember, el('span', {}, t('Remember it on this computer'), ' ', el('small', {}, t('in the safe place where the system keeps passwords')))), problem);
}

/** Where the key in use comes from, with a button to remove it. */
export function keyState(removed) {
  const source = app.state.keys.openrouter;
  const text = { session: t('A key is in use until you close the app.'), saved: t('A key is saved on this computer.'), environment: t('The key in OPENROUTER_API_KEY is in use.') }[source];
  return el('div.row', {}, el('span.grow', {}, text), source !== 'environment' && el('button.b.plain', { type: 'button', onclick: async () => {
    if (await act('forget_key', { service: 'openrouter' }) === undefined) return;
    answers.delete('openrouter');
    await refreshState();
    removed();
  } }, t('Remove it')));
}

// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// What can be done with a register, from the list and from its own screen.
import { $, el } from './dom.js';
import { t, tn } from './text.js';
import { act } from './api.js';
import { ask, menuButton, toast } from './widgets.js';
import { isRunning, isWaiting, poll } from './state.js';

/** Show a screen, drawing it again if it is already there. */
export function goTo(hash) { if (location.hash === hash) dispatchEvent(new Event('hashchange')); else location.hash = hash; }
export const openRegister = (id, finding = null) => goTo(`#register/${id}${finding ? `/${encodeURIComponent(finding)}` : ''}`);

/** Point at the folder that was moved. Results and marks follow it. */
export async function findFolder(register) {
  const id = await act('relocate', { register: register.id });
  if (!id) return;
  toast(t('Folder found: results and marks are still there.'));
  openRegister(id);
}

/** Download the pages that are not here, in the folder where the register is or was. */
export async function complete(register) {
  if (await act('complete', { register: register.id }) !== undefined) await poll();
}

export async function exportResults(register) {
  const path = await act('export', { register: register.id });
  if (path) toast(t('Saved in {path}', { path }), { label: t('Open the file'), run: () => act('open_export') });
}

/** Take a register off the list, after saying what happens to images, results and marks. `after` runs when it is done or undone. */
export async function remove(register, after) {
  if (isRunning('search', register.id) || isRunning('download', register.id)) { toast(t('Wait for the current operation to finish.')); return; }
  const kept = t('The images stay in their folder. Results and marks come back if you add the register again.'), says = el('p', {}, kept);
  const forGood = el('input', { type: 'checkbox', onchange: () => {
    $('#dialog .danger').textContent = forGood.checked ? t('Delete for good') : t('Take off the list');
    says.textContent = forGood.checked ? t('The images stay in their folder. Results and marks are deleted, and cannot be recovered.') : kept;
  } });
  const agreed = await ask({
    title: t('Take {title} off the list?', register), yes: t('Take off the list'), danger: true,
    body: el('div.stack', {},
      !register.damaged && says,
      isWaiting('search', register.id) && el('p', {}, t('Its search, which is waiting for its turn, will not be made.')),
      register.damaged && el('p', {}, t('The file is kept with another name, in case it can be repaired.')),
      !register.damaged && register.surnames.length > 0 && el('label.check', {}, forGood, t('Also delete results and marks for good'))),
  });
  if (!agreed || await act('forget', { register: register.id, delete_results: forGood.checked }) === undefined) return;
  const row = () => $(`.registers a[href="#register/${register.id}"]`), at = [...document.querySelectorAll('.registers a.main')].indexOf(row());
  const undo = { label: t('Put it back'), run: async () => { await act('restore', { register: register.id }); await after(); row()?.focus(); } };
  toast(t('Taken off the list.'), forGood.checked || register.damaged ? null : undo);
  await after();
  const rows = document.querySelectorAll('.registers a.main');  // the focus goes to the one that took its place
  (rows[Math.min(at, rows.length - 1)] ?? $('#view h1'))?.focus();
}

/** The same for those that were ticked in the list. */
export async function removeMany(registers, after) {
  const free = registers.filter(r => !isRunning('search', r.id) && !isRunning('download', r.id));
  if (!free.length) { toast(t('Wait for the current operation to finish.')); return; }
  const agreed = await ask({
    title: tn(free.length, 'Take {count} register off the list?', 'Take {count} registers off the list?'), yes: t('Take off the list'), danger: true,
    body: el('p', {}, t('The images stay in their folder. Results and marks come back if you add the register again.')),
  });
  if (!agreed) return;
  const gone = [];
  for (const { id } of free) { if (await act('forget', { register: id, delete_results: false }) === undefined) break; gone.push(id); }
  toast(tn(gone.length, '{count} register taken off the list.', '{count} registers taken off the list.'), gone.length > 0 && { label: t('Put them back'), run: async () => { for (const register of gone) await act('restore', { register }); await after(); } });
  await after();
  $('#view h1')?.focus();
}

/** The "…" button of a register. */
export function registerMenu(register, { after, hasResults }) {
  const missing = register.total - register.pages;
  return menuButton(t('What to do with {title}', register), [
    register.exists && { icon: 'folder', text: t('Open the folder'), run: () => act('open_folder', { register: register.id }) },
    !register.exists && !register.damaged && { icon: 'folder', text: t('Find the folder'), run: () => findFolder(register) },
    hasResults && { icon: 'sheet', text: t('Save the results in a file'), run: () => exportResults(register) },
    register.url && (missing > 0 || !register.exists) && { icon: 'download', text: register.exists ? tn(missing, 'Download the missing page', 'Download the {count} missing pages') : t('Download it again'), run: () => complete(register) },
    { icon: 'remove', text: t('Take off the list'), run: () => remove(register, after) },
  ]);
}

/** "15 pages", or how many of them are here. */
export const pagesText = r => r.total > r.pages ? t('{pages} of {total} pages downloaded', r) : tn(r.pages, '{count} page', '{count} pages');

// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Asking Python. Each action is a method marked with @action in desktop/api.py.
import { t } from './text.js';
import { toast } from './widgets.js';

/** Run an action and wait for its answer. A failure raises an Error with the `code` of the Python exception. */
export async function call(action, body = {}) {
  let answer;
  try {
    const reply = await fetch(`/api/${action}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    answer = await reply.json();
  } catch {
    throw Object.assign(new Error(t('The app does not answer. Close it and open it again.')), { code: 'no_answer' });
  }
  if (answer.error) throw Object.assign(new Error(answer.error.message), { code: answer.error.code });
  return answer.result;
}

/** For buttons: a failure is shown to the user, and the answer is undefined. */
export async function act(action, body) {
  try { return await call(action, body); } catch (error) { toast(explain(error)); return undefined; }
}

export const openWebsite = url => act('open_website', { url });

const KNOWN = {
  all_read: () => t('These pages were already read for these surnames.'),
  bad_index: () => t('The list of pages of this register is damaged. Download it again.'),
  bad_page_list: () => t('Write the pages with numbers, for example 1-20, or 3,7,12.'),
  bad_pages: error => t('Some of these pages are not on this computer, which has: {pages}.', { pages: error.message.match(/has pages ([\d,-]+)/)?.[1] ?? '' }),
  bad_surname: () => t('Write surnames of at least three letters, without given names, separated by commas.'),
  busy: () => t('Wait for the current operation to finish.'),
  file: () => t('A file or a folder cannot be read or written. Check that the disk is connected and has free space.'),
  folder_missing: () => t('The folder of this register was moved or deleted.'),
  manifest: () => t('This page of the portal does not contain a register. Open the one that shows the images and copy its address.'),
  missing_key: () => t('OpenRouter needs an API key.'),
  model_required: () => t('Choose one of the Ollama models on this computer.'),
  network: () => t('The site does not answer. Check the connection and try again.'),
  no_answer: () => t('The app does not answer. Close it and open it again.'),
  no_images: () => t('There are no images in this folder. Choose the one that directly contains them.'),
  no_keyring: () => t('This computer has no place to save the key safely. You can use it without saving it.'),
  not_installed: () => t('The program is not installed on this computer, or it is not running.'),
  old_plan: () => t('Something has changed: look again at what will be sent.'),
  other_register: () => t('This folder holds another register: its pages are different.'),
  quota: () => t('The quota is almost used up: a search would wait for its renewal.'),
  service_failed: () => t('Who reads the pages stopped answering. Try again in a few minutes.'),
  unknown_model: () => t('This model does not exist any more. Choose another one.'),
  unknown_register: () => t('This register is no longer in the list.'),
  url_trust: () => t('This is not an address of the Portale Antenati. Copy it from the page of the register.'),
  validation: () => t('This is not an address of the Portale Antenati. Copy it from the page of the register.'),
  waf_challenge: () => t('The portal is refusing automatic requests. Try again later.'),
};

/** What happened and what to do, in plain words. */
export const explain = error => KNOWN[error.code]?.(error) ?? t('Something went wrong: {details}', { details: error.message });

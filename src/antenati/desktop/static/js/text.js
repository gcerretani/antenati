// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Text in the language of the user. The words are in desktop/messages.py, in the four languages.
let messages = {}, language = 'en';

export async function loadMessages() {
  ({ messages, language } = await (await fetch('/messages')).json());
  document.documentElement.lang = language;
}

/** Translate: `t('Page {number}', { number: 3 })`. The English text is also the key, and must be written in full here. */
export function t(message, values = {}) {
  const text = (messages[message] ?? message).replace(/\{(\w+)\}/g, (_, name) => values[name] ?? '');
  return language === 'it' ? text.replace(/\ba (?=A[a-z])/g, 'ad ') : text;
}

/** The same with a number: `tn(3, '{count} page', '{count} pages')`. */
export function tn(count, one, many, values = {}) {
  return t(count === 1 ? one : many, { count, ...values });
}

export const usd = value => { const few = value > 0 && value < .01; return `${few ? '< ' : ''}${(few ? .01 : value).toLocaleString(language, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} USD`; };
const format = (when, options) => new Date(when).toLocaleString(language, options);
export const time = when => format(when, { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
export const day = when => format(when, { day: 'numeric', month: 'long', year: 'numeric' });

/** How many pages are in "3-5,9". */
export const countPages = ranges => ranges ? ranges.split(',').reduce((sum, part) => { const [first, last = first] = part.split('-').map(Number); return sum + last - first + 1; }, 0) : 0;

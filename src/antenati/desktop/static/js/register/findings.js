// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// How results are called and shown. A finding is one surname on one page, as made by `finding_payload` in search/export.py:
// { id, status, surname, page, written_as, reread, acts: [{ people, event, date, others }], places, read_by, marks }.
import { el } from '../dom.js';
import { t } from '../text.js';

export const STATUSES = ['confirmed', 'similar', 'to_check'];
export const MARKS = ['yes', 'no', 'later'];
export const statusTitle = status => ({ confirmed: t('Read twice'), similar: t('Similar readings'), to_check: t('Seen only once') })[status];
export const statusHint = status => ({
  confirmed: t('The second time without knowing the surname'), similar: t('A variant, a misreading or another family'), to_check: t('It may be a mistake: look at the page'),
})[status];
export const markName = mark => ({ yes: t('Right person'), no: t('Not this one'), later: t('Not sure yet') })[mark];
export const markOf = f => f.marks.user?.mark ?? null;

export const person = f => f.acts.length ? f.acts.flatMap(a => a.people.map(p => p.name)).join(', ') : `“${f.written_as}”`;
export function details(f) {
  const act = f.acts[0];
  if (!act) return f.reread ? t('Seen once, not found when reading again') : t('Seen once, not read again');
  return [f.acts.length === 1 && act.people.length === 1 && act.people[0].role, act.event, act.date].filter(Boolean).join(', ');
}
export const others = f => f.acts[0]?.others.length ? `${t('With')} ${f.acts[0].others.join(', ')}` : '';
export function agentNote(f, tag = 'p') {
  const m = f.marks.agent;
  return m && el(`${tag}.soft`, {}, `${t('An AI agent says')}: ${markName(m.mark)}${m.note ? `. ${m.note}` : ''}`);
}

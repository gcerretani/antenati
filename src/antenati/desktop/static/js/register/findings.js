// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// How results are called and shown. A finding is one surname on one page, as made by `finding_payload` in search/export.py:
// { id, status, surname, page, written_as, reread, acts: [{ people, event, date, number, others }], places, read_by, marks }.
import { el } from '../dom.js';
import { t, tn } from '../text.js';

export const STATUSES = ['confirmed', 'similar', 'to_check'];
export const MARKS = ['yes', 'no', 'later'];
export const statusTitle = status => ({ confirmed: t('Read twice'), similar: t('Similar readings'), to_check: t('Seen only once') })[status];
export const statusHint = status => ({
  confirmed: t('Read again from scratch, without being told the surname'), similar: t('A variant, a misreading or another family'), to_check: t('It may be a mistake: look at the page'),
})[status];
/** A page may have more than one person with the same surname: then the judgement is about the page, not about one of them. */
export const many = f => f.acts.reduce((sum, act) => sum + act.people.length, 0) > 1;
export const markName = (mark, f) => many(f) ? { yes: t('Someone I look for'), no: t('Nobody I look for'), later: t('Not sure yet') }[mark] : { yes: t('Right person'), no: t('Not this one'), later: t('Not sure yet') }[mark];
export const markOf = f => f.marks.user?.mark ?? null;

const VAGUE = ['altro', 'altra', 'other', 'autre', 'otro'];  // a role that says nothing
const namesOf = act => act.people.map(p => p.name).join(', ');
export const person = f => f.acts.length ? f.acts.map(namesOf).join(', ') : `“${f.written_as}”`;
function detailsOf(act) {
  const role = act.people.length === 1 && !VAGUE.includes(act.people[0].role?.toLowerCase()) && act.people[0].role;
  return [role, act.event, act.date, act.number && t('no. {number}', act)].filter(Boolean).join(', ');
}
const notRead = f => f.reread ? t('Seen once, not found when reading again') : t('Seen once, not read again');
/** On one line, for where there is little room. */
export const details = f => !f.acts.length ? notRead(f) : f.acts.length === 1 ? detailsOf(f.acts[0]) : tn(f.acts.length, '{count} record', '{count} records');
/** Each act by itself: who, what and when, and with `others` who else is named in it. */
export const records = (f, { others = false } = {}) => !f.acts.length ? [el('b', {}, person(f)), el('small', {}, notRead(f))]
  : f.acts.map(act => el('span.record', {}, el('b', {}, namesOf(act)), el('small', {}, detailsOf(act)), others && act.others.length > 0 && el('small.others', {}, `${t('With')} ${act.others.join(', ')}`)));
export function agentNote(f, tag = 'p') {
  const m = f.marks.agent;
  return m && el(`${tag}.soft`, {}, `${t('An AI agent says')}: ${markName(m.mark, f)}${m.note ? `. ${m.note}` : ''}`);
}

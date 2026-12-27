// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// How results are called and shown. A finding is one surname on one page, as made by `finding_payload` in search/export.py:
// { id, status, surname, page, written_as, reread, acts: [{ people, event, date, number, others }], places, read_by, marks }.
import { el } from '../dom.js';
import { t, tn } from '../text.js';
import { app } from '../state.js';

export const STATUSES = ['confirmed', 'similar', 'to_check'];
export const MARKS = ['yes', 'no', 'later'];
export const statusTitle = status => ({ confirmed: t('Read twice'), similar: t('Similar readings'), to_check: t('Seen only once') })[status];
export const statusHint = status => ({
  confirmed: t('Read again from scratch, without being told the surname'), similar: t('A variant, a misreading or another family'), to_check: t('It may be a mistake: look at the page'),
})[status];
/** A page may have more than one person with the same surname: then the judgement is about the page, not about one of them. */
export const many = f => f.acts.reduce((sum, act) => sum + act.people.length, 0) > 1;
export const markName = (mark, f) => many(f) ? { yes: t('Someone I look for'), no: t('Nobody I look for'), later: t('Not sure yet') }[mark] : { yes: t('Right person'), no: t('Not this one'), later: t('Not sure yet') }[mark];
/** The people of a result, and those the user chose among them. */
export const peopleOf = f => f.acts.flatMap(act => act.people.map(p => ({ ...p, act })));
export const chosenOf = f => peopleOf(f).filter(p => f.marks.user?.people?.includes(p.id));
/** Which act somebody is in: two people may have the same name. */
export const where = p => [p.role && !VAGUE.includes(p.role.toLowerCase()) && p.role, p.act.event, p.act.number && t('no. {number}', p.act), p.act.date].filter(Boolean).join(', ');
export const markOf = f => f.marks.user?.mark ?? null;

const VAGUE = ['altro', 'altra', 'other', 'autre', 'otro'];  // a role that says nothing
const namesOf = act => act.people.map(p => p.name).join(', ');
export const person = f => f.acts.length ? f.acts.map(namesOf).join(', ') : `“${f.written_as}”`;
/** For a message: a page may have a dozen people. */
export const short = f => many(f) ? `${f.surname}, ${t('page {page}', f)}` : person(f);
function detailsOf(act) {
  const written = act.people.length === 1 && act.people[0].role, role = written && !VAGUE.includes(written.toLowerCase()) && written.replace(/^compare$/i, 'padrino (compare)');  // alone, it reads as a verb
  return [role, act.event, act.date, act.number && t('no. {number}', act)].filter(Boolean).join(', ');
}
const notRead = f => f.status === 'confirmed' ? t('Surname read twice.') : f.reread ? t('Seen once, not found when reading again') : t('Seen once, not read again');
/** On one line, for where there is little room. */
export const details = f => !f.acts.length ? notRead(f) : f.acts.length === 1 ? detailsOf(f.acts[0]) : tn(f.acts.length, '{count} record', '{count} records');
/** Each act by itself: who, what and when, and with `others` who else is named in it. Beyond `most` acts, how many more, or with `rest` who. */
export const records = (f, { others = false, most = Infinity, rest = false } = {}) => !f.acts.length ? [el('b', {}, person(f)), el('small', {}, notRead(f))]
  : [...f.acts.slice(0, most).map(act => el('span.record', {}, el('b', {}, namesOf(act)), el('small', {}, detailsOf(act)), others && act.others.length > 0 && el('small.others', {}, `${t('With')} ${act.others.join(', ')}`))),
    f.acts.length > most && el('small.record', {}, rest ? `${t('Also')}: ${f.acts.slice(most).map(namesOf).join(', ')}` : tn(f.acts.length - most, 'and {count} more record', 'and {count} more records'))];
export function agentNote(f, tag = 'p') {
  const m = f.marks.agent;
  return m && el(`${tag}.soft`, {}, `${t('An AI agent says')}: ${markName(m.mark, f)}${m.note ? `. ${m.note}` : ''}`);
}

/** "Which of them?": a box for each person of the page. `onchange` gets the names that are ticked. */
export function whichOnes(f, onchange, { asked = false } = {}) {
  const chosen = new Set(chosenOf(f).map(p => p.id));
  return el('fieldset.which', {}, el(asked ? 'legend.unseen' : 'legend', {}, t('Which of them?')), peopleOf(f).map(({ id, name, ...rest }, i) => el('label.check', {}, el('input', { type: 'checkbox', checked: chosen.has(id), 'data-key': `who-${f.id}-${id}`, onchange: e => {
    if (e.target.checked) chosen.add(id); else chosen.delete(id);
    onchange([...chosen]);
  } }), el('span.grow', {}, name, el('small', {}, where(rest))), asked && i < 9 && app.state.settings.shortcuts && el('kbd', { 'aria-hidden': 'true' }, String(i + 1)))));
}

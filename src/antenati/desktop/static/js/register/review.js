// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The review one at a time: one question for each result, and at the end what came out of it.
import { $, el, fill, icon } from '../dom.js';
import { app } from '../state.js';
import { t, tn } from '../text.js';
import { announce } from '../widgets.js';
import { exportResults } from '../registers.js';
import { agentNote, chosenOf, many, markName, markOf, person, records, short, where, whichOnes } from './findings.js';

export class Review {
  /** `findings` are asked about in this order; the list does not change while the user answers. */
  constructor(screen, findings) {
    Object.assign(this, { screen, ids: findings.map(f => f.id), at: 0, began: screen.judgements.length });
  }

  get finding() { return this.screen.findings.find(f => f.id === this.ids[this.at]) ?? null; }

  /** The data were read again: results never disappear, but be ready for it. */
  refresh() {
    this.ids = this.ids.filter((id, i) => i < this.at || this.screen.findings.some(f => f.id === id));
    this.screen.finding = this.finding;
  }

  go(at) {
    if (at !== this.at) this.who = false;
    this.at = Math.max(0, Math.min(this.ids.length, at));
    this.screen.choose(this.finding);
    // Another question: it must be seen, and read aloud, before anything can be answered.
    this.screen.side.scrollTop = 0;
    ($('[data-landing]', this.screen.side) ?? $('h1', this.screen.side))?.focus();
  }

  async answer(value) {
    const { at, finding } = this;
    if (!finding || this.busy || this.who) return;
    this.busy = true;
    const done = await this.screen.judge(finding, value);
    this.busy = false;
    if (!done) return;
    this.who = value === 'yes' && many(finding);  // then ask which of them
    this.go(this.who ? at : at + 1);
  }

  /** The user turned the page, perhaps because the act goes on there. */
  away() { return Boolean(this.finding && !this.who && this.screen.page !== this.finding.page); }
  comeBack() { this.screen.choose(this.finding); }

  /** While it asks which of them: a figure ticks a person, Enter goes on. */
  keyPressed({ key, target }) {
    if (key.toLowerCase() === 'z' && this.away()) { this.comeBack(); return true; }
    if (!this.who) return false;
    if (key === 'Enter' && !target.closest('button, a')) { this.go(this.at + 1); return true; }
    const box = [...this.screen.side.querySelectorAll('.which input')][Number(key) - 1];
    box?.click();
    return Boolean(box);
  }

  /** The judgement about this result was undone: ask again. */
  askAgain(id) {
    const at = this.ids.indexOf(id);
    this.who = false;
    this.go(at < 0 ? this.at : at);
    announce($('h1', this.screen.side)?.textContent ?? '');
  }

  draw(side) {
    const { screen, finding: f } = this, last = screen.judgements.length > this.began && screen.judgements.at(-1), lastFinding = last && screen.findings.find(x => x.id === last.id);
    const top = [el('div', {}, el('button.b.plain', { type: 'button', onclick: () => screen.endReview() }, icon('back'), t('Back to the list'))), el('p.soft', {}, screen.data.title)];
    const undo = last && el('div.undo', {}, el('span', {}, `${short(lastFinding)}: ${markName(markOf(lastFinding), lastFinding).toLowerCase()}`), el('button.b.plain', { type: 'button', onclick: () => screen.undo() }, t('Undo the judgement')));
    if (!f) { fill(side, top, this.summary(), undo); return; }
    if (this.who) {
      fill(side, top, el('div.ask', {}, el('h1', { tabindex: -1, 'data-landing': true, 'data-key': 'question' }, t('Which of them?')), el('p.soft', {}, t('Tick the people you look for. You can also go on without choosing.')), whichOnes(f, people => this.screen.mark(f, 'yes', people), { asked: true }),
        el('button.b.main', { type: 'button', onclick: () => this.go(this.at + 1) }, t('Go on'), el('kbd', {}, '↵'))), undo);
      return;
    }
    const evidence = { confirmed: t('Surname read twice.'), similar: t('Similar surname: compare it with the image.'), to_check: t('Seen only once: it may be a mistake.') }[f.status];
    fill(side, top, el('div.ask', {},
      el('p.soft', {}, t('{at} of {all}, page {page}', { at: this.at + 1, all: this.ids.length, page: f.page })),
      el('h1', { tabindex: -1, 'data-landing': true, 'data-key': 'question' }, !f.acts.length ? t('Do you read {surname} on page {page}?', f) : many(f) ? t('Is anyone here who you are looking for?') : t('{person}: is this who you are looking for?', { person: person(f) })),
      el('div.records', {}, records(f, { others: true })), agentNote(f),
      el('p', { class: f.status === 'confirmed' ? 'note good' : 'note warn' }, evidence),
      screen.toFind() && el('p.where', {}, t('Where it is written on the page is not known.'), ' ', el('button.b', { type: 'button', 'aria-disabled': String(Boolean(screen.finding_name)), title: screen.findHint(), onclick: () => screen.findName() }, icon('target'), screen.finding_name ? t('Looking for it…') : t('Find the name'))),
      el('div.answers', {}, this.away() && el('div.note.stack', {}, el('p', {}, t('You are looking at page {number}, the question is about page {page}.', { number: screen.page, page: f.page })), el('div', {}, el('button.b', { type: 'button', onclick: () => this.comeBack() }, icon('back'), t('Back to page {page}', f), app.state.settings.shortcuts && el('kbd', { 'aria-hidden': 'true' }, 'Z')))),
        screen.markButtons(m => this.answer(m), { keys: true })),
      el('div.row', {}, el('button.b.plain', { type: 'button', disabled: this.at === 0, onclick: () => this.go(this.at - 1) }, t('Previous')), el('button.b.plain', { type: 'button', onclick: () => this.go(this.at + 1) }, t('Skip'))),
      undo, el('p.hint', {}, t('A record may continue on the next page.'))));
  }

  summary() {
    const { screen } = this, all = screen.findings, right = all.filter(f => markOf(f) === 'yes'), open = all.filter(f => !['yes', 'no'].includes(markOf(f)));
    return el('div.ask', {}, el('h1', { tabindex: -1, 'data-landing': true, 'data-key': 'question' }, right.length ? tn(right.length, '{count} good result', '{count} good results') : t('Review finished')),
      right.length > 0 && el('ul.found', {}, right.map(f => el('li', {}, chosenOf(f).length ? chosenOf(f).map(p => el('span.record', {}, el('b', {}, p.name), el('small', {}, where(p)))) : records(f), el('small', {}, t('page {page}', f))))),
      open.length > 0 && el('p.note.warn', {}, tn(open.length, '{count} result is still open.', '{count} results are still open.'), el('span.row', {}, el('button.b', { type: 'button', onclick: () => screen.startReview(open) }, t('Look at them again')))),
      el('button.b.main', { type: 'button', onclick: () => exportResults(screen.data) }, icon('sheet'), t('Save the results in a file')),
      el('button.b', { type: 'button', onclick: () => screen.endReview() }, t('Back to the list')));
  }
}

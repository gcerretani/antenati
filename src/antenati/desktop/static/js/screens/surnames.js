// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The surnames searched for so far, and for each of them in which registers it was found, was not seen, or was never looked for.
import { $, el, fill, icon } from '../dom.js';
import { t, tn } from '../text.js';
import { call } from '../api.js';
import { skeleton } from '../widgets.js';
import { Screen } from '../screen.js';
import { app } from '../state.js';
import { compare, plain } from '../grouping.js';

const MANY = 12;  // from here on, the list can be filtered
let written = '', onlyTodo = false;
const found = s => s.confirmed + s.similar + s.to_check;
const searched = s => [...s.found, ...s.not_seen, ...s.partly_read];

export class SurnamesScreen extends Screen {
  get title() { return this.name ?? t('Surnames'); }

  async open(name) {
    this.wanted = name;
    fill(this.view, skeleton());
    await this.refresh();
  }

  async jobChanged(name, job, change) {
    if (name === 'search' && change === 'ended') await this.refresh();
    return false;
  }

  async refresh() {
    const one = this.wanted && await call('surname', { surname: this.wanted });
    if (one && searched(one).length) { this.name = one.surname; this.drawOne(one); return; }
    this.surnames = (await call('surnames')).map(s => ({ name: s.surname, seen: s.registers }));
    this.drawAll();
  }

  drawAll() {
    this.list = el('div.stack');
    fill(this.view, el('div.page', {}, el('div.stack', {}, el('h1', { tabindex: -1 }, t('Surnames')), el('p', {}, t('What you have searched for so far, in all your registers.'))),
      this.surnames.length > MANY && this.filters(), this.list));
    this.drawList();
  }

  drawList() {
    const shown = this.surnames.filter(s => plain(s.name).includes(plain(written)) && (!onlyTodo || s.seen.some(x => x.to_judge)));
    const all = () => { written = ''; onlyTodo = false; this.drawAll(); $('input[type=search]', this.view)?.focus(); };
    if (!this.surnames.length) fill(this.list, el('p.soft', {}, t('You have not searched for any surname yet. Open a register to begin.')), el('div', {}, el('a.b', { href: '#registers' }, t('My registers'))));
    else if (!shown.length) fill(this.list, el('p.soft', { role: 'status' }, t('No surname matches.')), el('div', {}, el('button.b', { type: 'button', onclick: all }, t('Show them all'))));
    else fill(this.list, el('ul.simple.links', {}, shown.map(s => {
      const results = s.seen.reduce((sum, x) => sum + found(x), 0), todo = s.seen.reduce((sum, x) => sum + x.to_judge, 0), right = s.seen.reduce((sum, x) => sum + x.right, 0);
      return el('li', {}, el('a', { href: `#surnames/${encodeURIComponent(s.name)}` }, el('b', {}, s.name), el('span.grow.soft', {}, `${tn(results, '{count} result', '{count} results')}, ${tn(s.seen.length, 'searched in {count} register', 'searched in {count} registers')}`),
        right > 0 && el('span.tag.yes', {}, tn(right, '{count} right', '{count} right ones')), todo > 0 && el('span.tag.todo', {}, t('{count} to judge', { count: todo })), icon('open')));
    })));
  }

  filters() {
    const field = el('input', { type: 'search', value: written, placeholder: t('Surname'), 'aria-label': t('Look for a surname'), 'data-key': 'surname', oninput: () => { written = field.value; this.drawList(); } });
    return el('div.row', {}, el('div.grow.finder', {}, field), el('label.check', {}, el('input', { type: 'checkbox', checked: onlyTodo, 'data-key': 'todo', onchange: e => { onlyTodo = e.target.checked; this.drawList(); } }), t('Only those still to judge')));
  }

  drawOne(surname) {
    const inOrder = registers => [...registers].sort((a, b) => compare(a.title, b.title));
    const groups = [
      [t('Found'), surname.found, null],
      [t('Not seen'), surname.not_seen, t('Every page was read, but the surname may have been missed.')],
      [t('Read only in part, not seen so far'), surname.partly_read, null],
    ];
    const never = inOrder(surname.never_searched.filter(r => r.exists)), partly = searched(surname).filter(r => r.exists && r.read < r.pages);
    const search = registers => { app.selection = new Set(registers.map(r => r.id)); location.hash = `#search/${encodeURIComponent(surname.surname)}`; };
    fill(this.view, el('div.page', {}, el('div', {}, el('a.b.plain', { href: '#surnames' }, icon('back'), t('All surnames'))), el('h1', { tabindex: -1 }, surname.surname),
      groups.map(([title, list, hint]) => list.length > 0 && el('section.stack', {}, el('div', {}, el('h2', {}, `${title} (${list.length})`), hint && el('p.soft', {}, hint)), el('ul.simple.links', {}, inOrder(list).map(r => this.row(r))))),
      partly.length > 0 && el('div', {}, el('button.b', { type: 'button', onclick: () => search(partly) }, icon('search'), tn(partly.length, 'Read the missing pages of {count} register', 'Read the missing pages of {count} registers'))),
      never.length > 0 && el('section.stack', {}, el('h2', {}, `${t('Never searched here')} (${never.length})`),
        el('div', {}, el('button.b.main', { type: 'button', onclick: () => search(never) }, icon('search'), tn(never.length, 'Search in {count} register', 'Search in {count} registers'))),
        el('details', {}, el('summary', {}, t('Which ones')), el('ul.simple.links', {}, never.map(r => el('li', {}, el('a', { href: `#register/${r.id}` }, el('span.grow', {}, r.title, ' ', el('small', {}, r.context[0] ?? '')), icon('open')))))))));
  }

  row(r) {
    const parts = [r.confirmed && t('{count} read twice', { count: r.confirmed }), r.similar && t('{count} similar', { count: r.similar }), r.to_check && t('{count} seen only once', { count: r.to_check })].filter(Boolean);
    const read = r.read < r.total && tn(r.read, '{count} page read of {pages}.', '{count} pages read of {pages}.', { pages: r.total });
    return el('li', {}, el('a', { href: `#register/${r.id}/${encodeURIComponent(`surname:${this.name}`)}` }, el('span.grow', {}, el('b', {}, r.title), el('small', {}, [r.context[0], parts.join(', '), read].filter(Boolean).join(' · '))),
      r.right > 0 && el('span.tag.yes', {}, tn(r.right, '{count} right', '{count} right ones')), r.to_judge > 0 && el('span.tag.todo', {}, t('{count} to judge', { count: r.to_judge })), icon('open')));
  }
}

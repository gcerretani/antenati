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
    this.registers = (await call('registers')).filter(r => !r.damaged);
    const all = new Map();  // by key: the same surname may have been written in two ways
    for (const register of this.registers) for (const s of register.searched) {
      if (!all.has(s.key)) all.set(s.key, { key: s.key, name: s.surname, seen: [] });
      all.get(s.key).seen.push({ register, ...s });
    }
    this.surnames = [...all.values()].sort((a, b) => compare(a.name, b.name));
    const one = this.wanted && this.surnames.find(s => plain(s.name) === plain(this.wanted));
    this.name = one?.name;
    if (one) this.drawOne(one); else this.drawAll();
  }

  drawAll() {
    fill(this.view, el('div.page', {}, el('div.stack', {}, el('h1', { tabindex: -1 }, t('Surnames')), el('p', {}, t('What you have searched for so far, in all your registers.'))),
      this.surnames.length > MANY && this.filters(),
      this.surnames.length ? el('ul.simple.links', {}, this.surnames.filter(s => plain(s.name).includes(plain(written)) && (!onlyTodo || s.seen.some(x => x.to_judge))).map(s => {
        const results = s.seen.reduce((sum, x) => sum + found(x), 0), todo = s.seen.reduce((sum, x) => sum + x.to_judge, 0), right = s.seen.reduce((sum, x) => sum + x.right, 0);
        return el('li', {}, el('a', { href: `#surnames/${encodeURIComponent(s.name)}` }, el('b', {}, s.name), el('span.grow.soft', {}, `${tn(results, '{count} result', '{count} results')}, ${tn(s.seen.length, 'searched in {count} register', 'searched in {count} registers')}`),
          right > 0 && el('span.tag.yes', {}, tn(right, '{count} right person', '{count} right people')), todo > 0 && el('span.tag.todo', {}, t('{count} to judge', { count: todo })), icon('open')));
      })) : el('div.stack', {}, el('p.soft', {}, t('You have not searched for any surname yet. Open a register to begin.')), el('div', {}, el('a.b', { href: '#registers' }, t('My registers'))))));
  }

  filters() {
    const field = el('input', { type: 'search', value: written, placeholder: t('Surname'), 'aria-label': t('Look for a surname'), 'data-key': 'surname', oninput: () => { written = field.value; this.drawAll(); $('input[type=search]', this.view).focus(); } });
    return el('div.row', {}, el('div.grow', {}, field), el('label.check', {}, el('input', { type: 'checkbox', checked: onlyTodo, 'data-key': 'todo', onchange: e => { onlyTodo = e.target.checked; this.drawAll(); } }), t('Only those still to judge')));
  }

  drawOne(surname) {
    const byTitle = (a, b) => compare(a.register.title, b.register.title);
    const seen = [...surname.seen].sort(byTitle), whole = x => x.read >= x.register.total, unread = x => x.read < x.register.pages && x.register.exists;
    const groups = [
      [t('Found'), seen.filter(found), null],
      [t('Not seen'), seen.filter(x => !found(x) && whole(x)), t('Every page was read, but the surname may have been missed.')],
      [t('Read only in part, not seen so far'), seen.filter(x => !found(x) && !whole(x)), null],
    ];
    const never = this.registers.filter(r => r.exists && !r.searched.some(s => s.key === surname.key)).sort((a, b) => compare(a.title, b.title));
    const search = registers => { app.selection = new Set(registers.map(r => r.id)); location.hash = `#search/${encodeURIComponent(surname.name)}`; };
    const partly = seen.filter(unread).map(x => x.register);
    fill(this.view, el('div.page', {}, el('div', {}, el('a.b.plain', { href: '#surnames' }, icon('back'), t('All surnames'))), el('h1', { tabindex: -1 }, surname.name),
      groups.map(([title, list, hint]) => list.length > 0 && el('section.stack', {}, el('div', {}, el('h2', {}, `${title} (${list.length})`), hint && el('p.soft', {}, hint)), el('ul.simple.links', {}, list.map(x => this.row(x))))),
      partly.length > 0 && el('div', {}, el('button.b', { type: 'button', onclick: () => search(partly) }, icon('search'), tn(partly.length, 'Read the missing pages of {count} register', 'Read the missing pages of {count} registers'))),
      never.length > 0 && el('section.stack', {}, el('h2', {}, `${t('Never searched here')} (${never.length})`),
        el('div', {}, el('button.b.main', { type: 'button', onclick: () => search(never) }, icon('search'), tn(never.length, 'Search in {count} register', 'Search in {count} registers'))),
        el('details', {}, el('summary', {}, t('Which ones')), el('ul.simple.links', {}, never.map(r => el('li', {}, el('a', { href: `#register/${r.id}` }, el('span.grow', {}, r.title, ' ', el('small', {}, r.context[0] ?? '')), icon('open')))))))));
  }

  row({ register, ...s }) {
    const parts = [s.confirmed && t('{count} read twice', { count: s.confirmed }), s.similar && t('{count} similar', { count: s.similar }), s.to_check && t('{count} seen only once', { count: s.to_check })].filter(Boolean);
    const read = s.read < register.total && tn(s.read, '{count} page read of {pages}.', '{count} pages read of {pages}.', { pages: register.total });
    return el('li', {}, el('a', { href: `#register/${register.id}` }, el('span.grow', {}, el('b', {}, register.title), el('small', {}, [register.context[0], parts.join(', '), read].filter(Boolean).join(' · '))),
      s.right > 0 && el('span.tag.yes', {}, tn(s.right, '{count} right person', '{count} right people')), s.to_judge > 0 && el('span.tag.todo', {}, t('{count} to judge', { count: s.to_judge })), icon('open')));
  }
}

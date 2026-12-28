// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The same surnames in several registers, chosen in the list: one form and one consent, then one search after the other.
import { el, fill, icon } from '../dom.js';
import { t, tn } from '../text.js';
import { call } from '../api.js';
import { iconButton, skeleton } from '../widgets.js';
import { Screen } from '../screen.js';
import { app } from '../state.js';
import { goTo, pagesText } from '../registers.js';
import { compare } from '../grouping.js';
import { showQueue } from './registers.js';
import { SearchForm } from '../search_form.js';

export class SearchScreen extends Screen {
  get title() { return t('Search in several registers'); }

  /** `surname` is already in the form, for those who come from the surnames. */
  async open(surname) {
    fill(this.view, skeleton());
    this.registers = (await call('registers')).filter(r => app.selection.has(r.id)).sort((a, b) => compare(a.title, b.title));
    if (surname) app.drafts.set('many', { ...app.drafts.get('many'), surnames: [surname] });
    this.draw();
  }

  draw() {
    if (this.closed) return;
    if (!this.registers.length) { goTo('#registers'); return; }
    this.form = new SearchForm({ registers: this.registers.map(r => r.id), draft: 'many', onstart: () => { app.selection.clear(); showQueue(); } });
    this.heading = el('h1', { tabindex: -1 });
    this.list = el('ul.simple');
    fill(this.view, el('div.page', {}, this.heading, el('div.panel', {}, this.form.node), el('section.stack', {}, el('h2', {}, t('Chosen registers')), this.list,
      el('div', {}, el('a.b', { href: '#registers' }, icon('back'), t('Choose other registers'))))));
    this.drawList();
    this.form.names.focus({ preventScroll: true });
  }

  drawList() {
    const { registers } = this;
    this.heading.textContent = tn(registers.length, 'Search in {count} register', 'Search in {count} registers');
    fill(this.list, registers.map(r => el('li', {}, el('span.grow', {}, r.title, ' ', el('small', {}, [r.context[0], pagesText(r)].filter(Boolean).join(' · '))), iconButton('remove', t('Leave out {title}', r), () => this.leaveOut(r)))));
  }

  leaveOut(register) {
    const at = this.registers.indexOf(register);
    app.selection.delete(register.id);
    this.registers = this.registers.filter(r => r !== register);
    if (!this.registers.length) { goTo('#registers'); return; }
    this.drawList();
    this.form.setRegisters(this.registers.map(r => r.id));
    this.list.children[Math.min(at, this.registers.length - 1)].querySelector('button').focus();  // the next one, to go on from the keyboard
  }
}

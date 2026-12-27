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
    const { registers } = this, count = registers.length;
    if (!count) { goTo('#registers'); return; }
    // The form is new when the registers change, but what was written in it is kept.
    const form = new SearchForm({ registers: registers.map(r => r.id), draft: 'many', onstart: () => { app.selection.clear(); showQueue(); } });
    fill(this.view, el('div.page', {}, el('h1', { tabindex: -1 }, tn(count, 'Search in {count} register', 'Search in {count} registers')),
      el('div.panel', {}, form.node),
      el('section.stack', {}, el('h2', {}, t('Chosen registers')), el('ul.simple', {}, registers.map(r => el('li', {}, el('span.grow', {}, r.title, ' ', el('small', {}, [r.context[0], pagesText(r)].filter(Boolean).join(' · '))),
        iconButton('remove', t('Leave out {title}', r), () => { app.selection.delete(r.id); this.registers = registers.filter(x => x !== r); this.draw(); })))),
      el('div', {}, el('a.b', { href: '#registers' }, icon('back'), t('Choose other registers'))))));
    form.names.focus({ preventScroll: true });
  }
}

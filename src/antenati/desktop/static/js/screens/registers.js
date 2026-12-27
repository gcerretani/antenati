// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// My registers: the first screen.
import { el, fill, icon } from '../dom.js';
import { day, t, tn } from '../text.js';
import { act, call, openWebsite } from '../api.js';
import { skeleton } from '../widgets.js';
import { Screen } from '../screen.js';
import { app } from '../state.js';
import { complete, findFolder, pagesText, registerMenu } from '../registers.js';
import { SERVICES, readiness, readinessText } from '../services.js';

const MANY = 6;  // from here on, looking for a register by eye takes too long
let sorting = 'used', wanted = '';  // kept while the app is open

export class RegistersScreen extends Screen {
  get title() { return t('My registers'); }

  async open() {
    fill(this.view, skeleton());
    await this.refresh();
  }

  async refresh() {
    this.registers = await call('registers');
    this.draw();
  }

  async jobChanged(name, job, change) {
    if (change !== 'progress') await this.refresh();
    return false;  // the message about the end is still needed
  }

  draw() {
    const { registers } = this, any = registers.length > 0;
    this.list = el('div', { 'aria-live': 'off' });
    fill(this.view, el('div.page', {},
      el('div.head', {}, el('h1.grow', { tabindex: -1 }, t('My registers')), any && el('a.b.main', { href: '#add' }, icon('add'), t('Add a register'))),
      !registers.some(r => r.surnames.length) && this.steps(),
      registers.length >= MANY && this.tools(),
      this.list));
    this.drawList();
  }

  // Shown until the first search: what is needed, in order, and what is already there.
  steps() {
    const { registers } = this, first = registers.find(r => r.exists), service = app.state.settings.service;
    const state = el('small', {}, t('Checking…')), reader = el('li', {}, el('div', {}, el('b', {}, t('Choose who reads the pages')), state), el('a.b', { href: '#readers' }, t('Choose')));
    readiness(service).then(r => {
      state.textContent = `${SERVICES[service]().name}: ${readinessText(r)}`;
      reader.classList.toggle('done', r.ready);
    });
    return el('ol.steps', {},
      el('li', { class: first ? 'done' : '' }, el('div', {}, el('b', {}, t('Add a register')), el('small', {}, t('From the Portale Antenati, or a folder of photos you already have.'))), el(first ? 'a.b' : 'a.b.main', { href: '#add' }, first ? t('Add another') : t('Add a register'))),
      reader,
      el('li', {}, el('div', {}, el('b', {}, t('Search for your surnames')), el('small', {}, t('The app shows the pages where they are written.'))), first && el('a.b.main', { href: `#register/${first.id}` }, t('Open the register'))));
  }

  tools() {
    const filter = el('input', { type: 'search', value: wanted, placeholder: t('Place, year or surname'), 'aria-label': t('Look for a register'), oninput: () => { wanted = filter.value; this.drawList(); } });
    const sort = el('select', { 'aria-label': t('Order'), onchange: () => { sorting = sort.value; this.drawList(); } },
      Object.entries({ used: t('Latest first'), title: t('By name'), to_judge: t('Still to judge first') }).map(([value, text]) => el('option', { value, selected: value === sorting }, text)));
    return el('div.row', {}, el('div.grow', {}, filter), el('div', {}, sort));
  }

  drawList() {
    const plain = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase(), words = plain(this.registers.length >= MANY ? wanted : '').split(/\s+/).filter(Boolean);
    const shown = this.registers.filter(r => { const text = plain(`${r.title} ${r.surnames.join(' ')} ${r.folder}`); return words.every(w => text.includes(w)); });
    if (sorting === 'title') shown.sort((a, b) => a.title.localeCompare(b.title, undefined, { numeric: true }));
    if (sorting === 'to_judge') shown.sort((a, b) => b.to_judge + b.later - a.to_judge - a.later);
    fill(this.list, shown.length ? el('ul.registers', {}, shown.map(r => this.row(r)))
      : this.registers.length ? el('p.soft', {}, t('No register matches.'))
        : el('p.soft', {}, t('Your registers will be listed here.'), ' ', el('button.b.plain', { type: 'button', onclick: () => openWebsite('https://antenati.cultura.gov.it/') }, t('Open the Portale Antenati'))));
  }

  row(r) {
    const twin = this.registers.some(x => x !== r && x.title === r.title), results = r.confirmed + r.similar + r.to_check;
    const tags = r.damaged ? [] : [
      r.right > 0 && el('span.tag.yes', {}, tn(r.right, '{count} right person', '{count} right people')),
      r.to_judge > 0 && el('span.tag.todo', {}, t('{count} to judge', { count: r.to_judge })),
      r.later > 0 && el('span.tag.later', {}, t('{count} not sure', { count: r.later })),
      results > 0 && !r.to_judge && !r.later && el('span.tag', {}, t('All judged')),
    ];
    const about = r.damaged ? t('The data of this register cannot be read: {folder}', r) : r.exists ? `${pagesText(r)} · ${day(r.used)}` : t('Folder not found: {folder}', r);
    const main = [
      r.exists && r.pages ? el('img', { src: `/image/${r.id}/first?width=120`, alt: '', loading: 'lazy' }) : el('span.none'),
      el('div', {}, el('b', {}, r.damaged ? t('Unreadable register') : r.title), el('small', { class: r.exists ? '' : 'wrap' }, about),
        twin && r.exists && el('small', {}, r.folder),
        !r.damaged && el('small', {}, r.surnames.length ? r.surnames.join(', ') : t('No surname searched yet'), r.partly_read.length > 0 && r.exists && ` (${t('read only in part')})`)),
      el('div.counts', {}, tags),
    ];
    return el('li', {}, r.damaged ? el('div.main', {}, main) : el('a.main', { href: `#register/${r.id}` }, main),
      !r.exists && !r.damaged && el('div.row', {}, el('button.b', { type: 'button', onclick: () => findFolder(r) }, icon('folder'), t('Find the folder')), r.url && el('button.b', { type: 'button', onclick: () => complete(r) }, icon('download'), t('Download it again'))),
      registerMenu(r, { after: () => this.refresh(), hasResults: results > 0 }));
  }
}

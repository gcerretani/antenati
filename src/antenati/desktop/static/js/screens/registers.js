// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// My registers: the first screen.
import { $, el, fill, icon } from '../dom.js';
import { day, t, tn } from '../text.js';
import { call, openWebsite } from '../api.js';
import { announce, skeleton } from '../widgets.js';
import { Screen } from '../screen.js';
import { app, isRunning, isWaiting, saveSettings } from '../state.js';
import { complete, findFolder, goTo, pagesText, registerMenu, removeMany } from '../registers.js';
import { archive, group, kindAndYear, plain, years } from '../grouping.js';
import { SERVICES, checking, readiness, readinessText } from '../services.js';

const MANY = 6;      // from here on, the list can also be searched and filtered
const TOO_MANY = 24; // from here on, the places are closed until they are opened

const FILTERS = {
  all: { name: () => t('All of them'), keep: () => true },
  queue: { name: () => t('Being searched'), keep: r => isRunning('search', r.id) || isWaiting('search', r.id) },
  to_judge: { name: () => t('To judge'), keep: r => r.to_judge + r.later > 0 },
  never: { name: () => t('Never searched'), keep: r => !r.damaged && !r.surnames.length },
  partly: { name: () => t('Read in part'), keep: r => r.partly_read.length > 0 },
  unfinished: { name: () => t('To finish'), keep: r => r.unfinished && !isRunning('search', r.id) && !isWaiting('search', r.id) },
  missing: { name: () => t('Without folder'), keep: r => !r.exists },
};
// Kept while the app is open: whoever comes back from a register finds the list as it was.
let filter = 'all', wanted = '', selecting = false;
const titleIn = r => `${archive(r)}/${r.title}`;
const opened = new Map();  // groups that the user opened or closed
let left = null;  // the register that was opened from here, and how far the list had been scrolled

/** The list, showing only the registers that are being searched. */
export function showQueue() { filter = 'queue'; wanted = ''; goTo('#registers'); }

export class RegistersScreen extends Screen {
  get title() { return t('My registers'); }

  async open() {
    fill(this.view, skeleton());
    this.registers = await call('registers');
    this.draw();
    if (!left) return;
    this.view.scrollTop = left.scroll;
    $(`a[href="#register/${left.id}"]`, this.list)?.focus({ preventScroll: true });
    left = null;
  }

  /** The data have changed. The list is drawn again; the field where the user may be writing, and the menu they may have opened, are left alone. */
  async refresh() {
    const registers = await call('registers');
    if (this.closed) return;
    const menu = $('.menu[open]', this.list);
    if (menu) { menu.addEventListener('toggle', () => this.refresh(), { once: true }); return; }
    const before = this.shape(), scroll = this.view.scrollTop;
    this.registers = registers;
    if (this.shape() === before) this.drawList(); else this.draw();
    this.view.scrollTop = scroll;
  }

  // What decides which parts there are above the list.
  shape() { const { registers } = this; return [registers.length > 0, registers.length > 1, registers.length >= MANY, registers.some(r => r.surnames.length), registers.some(r => r.exists)].join(); }

  async jobChanged(name, job, change) {
    if (change === 'ended') await this.refresh();
    return false;  // the message about the end is still needed
  }

  draw() {
    const { registers } = this, any = registers.length > 0, started = registers.some(r => r.surnames.length);
    this.many = registers.length >= MANY;
    this.list = el('div.list');
    this.bar = el('div.choice');
    fill(this.view, el('div.page', {},
      el('div.head', {}, el('h1.grow', { tabindex: -1 }, t('My registers')),
        registers.length > 1 && el('button.b', { type: 'button', 'data-key': 'choosing', 'aria-pressed': String(selecting), onclick: () => { selecting = !selecting; if (!selecting) app.selection.clear(); this.draw(); } }, selecting ? t('Cancel') : t('Choose several')),
        any && !selecting && el(started ? 'a.b.main' : 'a.b', { href: '#add' }, icon('add'), t('Add a register'))),
      !started && this.steps(),
      registers.length > 1 && this.tools(),
      this.list, this.bar));
    this.drawList();
  }

  // Shown until the first search: what is needed, in order, and what is already there.
  steps() {
    const { registers } = this, first = registers.find(r => r.exists), service = app.state.settings.service;
    const state = el('small', {}, checking(service)), reader = el('li', {}, el('div', {}, el('b', {}, t('Choose who reads the pages')), state), el('a.b', { href: '#readers' }, t('Choose')));
    readiness(service).then(r => {
      const { name } = SERVICES[service](), text = readinessText(r);
      state.textContent = text.startsWith(name) ? text : `${name}: ${text}`;
      reader.classList.toggle('done', r.ready);
    });
    return el('ol.steps', {},
      el('li', { class: first ? 'done' : '' }, el('div', {}, el('b', {}, t('Add a register')), el('small', {}, t('From the Portale Antenati, or a folder of photos you already have.'))), el(first ? 'a.b' : 'a.b.main', { href: '#add' }, first ? t('Add another') : t('Add a register'))),
      reader,
      el('li', {}, el('div', {}, el('b', {}, t('Search for your surnames')), el('small', {}, t('The app shows the pages where they are written.'))), first && el('a.b.main', { href: `#register/${first.id}` }, t('Open the register'))));
  }

  tools() {
    const search = el('input', { type: 'search', value: wanted, placeholder: t('Place, year or surname'), 'aria-label': t('Look for a register'), oninput: () => {
      wanted = search.value;
      clearTimeout(this.typing);
      this.typing = setTimeout(() => { this.drawList(); announce(tn(this.shown.length, '{count} register', '{count} registers')); }, this.registers.length > 300 ? 200 : 80);  // drawing a very long list takes a while
    } });
    const by = el('select', { onchange: async () => { await saveSettings({ group_by: by.value }); this.drawList(); } },
      Object.entries({ archive: t('Archive, as on the portal'), place: t('Place'), none: t('None, latest first') }).map(([value, text]) => el('option', { value, selected: value === app.state.settings.group_by }, text)));
    this.chips = el('div.chips', { role: 'group', 'aria-label': t('Show') });
    const group = el('label.beside', {}, t('Group by'), by);
    return el('div.stack', {}, el('div.row.fields-end', {}, el('div.grow', {}, search), group), this.chips);
  }

  // How many registers each filter would show, among those that match what was written.
  drawFilters(matching) {
    const chips = Object.entries(FILTERS).map(([key, f]) => [key, f, matching.filter(f.keep).length]).filter(([key, , count]) => key === 'all' || key === filter || count);
    fill(this.chips, chips.length > 1 && chips.map(([key, f, count]) => el('button', { type: 'button', 'data-key': `filter-${key}`, 'aria-pressed': String(filter === key), onclick: () => { filter = key; this.drawList(); } }, `${f.name()} (${count})`)));
  }

  // One register alone needs no titles above it.
  get grouped() { return this.registers.length > 1 ? app.state.settings.group_by : 'none'; }

  showAll() { filter = 'all'; wanted = ''; this.draw(); }

  drawList() {
    for (const id of app.selection) if (!this.registers.some(r => r.id === id)) app.selection.delete(id);
    if (!this.registers.some(FILTERS[filter].keep)) filter = 'all';  // such as when a queue has ended
    this.twins = new Map();  // how many registers have the same title in the same archive
    for (const r of this.registers) this.twins.set(titleIn(r), (this.twins.get(titleIn(r)) ?? 0) + 1);
    const words = this.registers.length > 1 ? plain(wanted).split(/\s+/).filter(Boolean) : [], keep = this.many ? FILTERS[filter].keep : () => true;
    const matching = this.registers.filter(r => { const text = plain([r.title, r.year, ...r.context, ...r.surnames, r.folder].join(' ')); return words.every(w => text.includes(w)); });
    this.shown = matching.filter(keep);
    if (this.many) this.drawFilters(matching);
    this.narrowed = words.length > 0 || filter !== 'all';
    const by = this.grouped;
    fill(this.list, !this.registers.length ? el('p.soft', {}, t('Your registers will be listed here.'), ' ', el('button.b.plain', { type: 'button', onclick: () => openWebsite('https://antenati.cultura.gov.it/') }, t('Open the Portale Antenati')))
      : !this.shown.length ? el('div.row', {}, el('p.soft', {}, t('No register matches.')), el('button.b.plain', { type: 'button', onclick: () => this.showAll() }, t('Show them all')))
        : by === 'none' ? this.rows(this.shown) : group(this.shown, by).map(g => this.group(g, 2)));
    this.drawChosen();
  }

  // A group with its title, which opens and closes it. A place with one register is just that register.
  group(g, level) {
    if (!g.groups && g.registers.length === 1 && g.key !== 'own') return this.rows(g.registers);
    const collection = level === 3 && g.groups;  // the middle level of the archive: only a title
    const isOpen = collection || (this.narrowed || (opened.get(g.key) ?? ( Boolean(g.groups) || this.shown.length <= TOO_MANY)));
    const inside = el('div.inside', { hidden: !isOpen });
    const put = () => fill(inside, g.groups ? this.inGroups(g.groups, level + 1) : this.rows(g.registers, { inPlace: g.key !== 'own' }));
    if (isOpen) put();
    const todo = g.registers.reduce((sum, r) => sum + r.to_judge, 0), later = g.registers.reduce((sum, r) => sum + r.later, 0), count = g.registers.length;
    const about = [tn(count, '{count} register', '{count} registers'), years(g.registers)].filter(Boolean).join(', ');
    const toggle = collection ? el('span.name', {}, g.name) : el('button.name', { type: 'button', 'data-key': `group-${g.key}`, 'aria-expanded': String(isOpen), onclick: () => {
      const now = inside.hidden;
      if (!this.narrowed) opened.set(g.key, now);  // while the list is filtered, nothing that matches is hidden
      inside.hidden = !now; toggle.setAttribute('aria-expanded', String(now));
      if (now) put();
    } }, icon('open'), g.name);
    return el(`section.group.level-${level}`, {}, el('div.group-head', {}, selecting && this.box(g.registers, g.name), el(`h${level}`, {}, toggle), (count > 1 || !collection) && el('span.soft', {}, about), el('span.grow'),
      todo > 0 && !collection && el('span.tag.todo', {}, t('{count} to judge', { count: todo })),
      !todo && later > 0 && !collection && el('span.tag.later', {}, t('{count} not sure', { count: later })),
      !collection && !selecting && g.registers.some(r => r.exists) && el('button.b.plain', { type: 'button', 'data-key': `search-${g.key}`, 'aria-label': `${t('Search here')}: ${g.name}`, onclick: () => { app.selection = new Set(g.registers.filter(r => r.exists).map(r => r.id)); location.hash = '#search'; } }, icon('search'), t('Search here'))), inside);
  }

  // Places with one register, next to each other, make one list.
  inGroups(groups, level) {
    const out = [];
    let alone = [];
    const flush = () => { if (alone.length) out.push(this.rows(alone)); alone = []; };
    for (const g of groups) if (!g.groups && g.registers.length === 1) alone.push(...g.registers); else { flush(); out.push(this.group(g, level)); }
    flush();
    return out;
  }

  rows(registers, options = {}) { return el('ul.registers', {}, registers.map(r => this.row(r, options))); }

  row(r, { inPlace = false } = {}) {
    const twin = this.twins.get(titleIn(r)) > 1, results = r.confirmed + r.similar + r.to_check;
    const tags = r.damaged ? [] : [
      isRunning('search', r.id) && el('span.tag.todo', {}, t('Searching')),
      isWaiting('search', r.id) && el('span.tag', {}, t('In the queue')),
      FILTERS.unfinished.keep(r) && el('span.tag.later', {}, t('Search to finish')),
      r.right > 0 && el('span.tag.yes', {}, tn(r.right, '{count} right', '{count} right ones')),
      r.to_judge > 0 && el('span.tag.todo', {}, t('{count} to judge', { count: r.to_judge })),
      r.later > 0 && el('span.tag.later', {}, t('{count} not sure', { count: r.later })),
      results > 0 && !r.to_judge && !r.later && el('span.tag', {}, t('All judged')),
    ];
    const byPlace = this.registers.length > 1 && this.grouped !== 'archive' && archive(r);  // the title does not say it
    const about = r.damaged ? t('The data of this register cannot be read: {folder}', r) : r.exists ? [byPlace, pagesText(r), !inPlace && t('used on {day}', { day: day(r.used) })].filter(Boolean).join(' · ') : t('Folder not found: {folder}', r);
    const title = r.damaged ? t('Unreadable register') : inPlace ? kindAndYear(r) : r.title;
    const main = [
      r.exists && r.pages ? el('img', { src: `/image/${r.id}/first?width=120`, alt: '', loading: 'lazy' }) : el('span.none'),
      el('div', {}, el('b', {}, title), el('small', { class: r.exists ? '' : 'wrap' }, about),
        twin && r.exists && el('small', {}, r.folder),
        !r.damaged && el('small', {}, r.surnames.length ? r.surnames.join(', ') : t('No surname searched yet'), r.partly_read.length > 0 && r.exists && ` (${t('read only in part')})`)),
      el('div.counts', {}, tags),
    ];
    return el('li', { class: selecting ? 'choosing' : '' }, selecting && this.box([r], r.title), r.damaged ? el('div.main', {}, main) : el('a.main', { href: `#register/${r.id}`, onclick: () => { left = { id: r.id, scroll: this.view.scrollTop }; } }, main),
      !r.exists && !r.damaged && el('div.row', {}, el('button.b', { type: 'button', onclick: () => findFolder(r) }, icon('folder'), t('Find the folder')), r.url && el('button.b', { type: 'button', onclick: () => complete(r) }, icon('download'), t('Download it again'))),
      registerMenu(r, { after: () => this.refresh(), hasResults: results > 0 }));
  }

  // Choosing several registers

  /** A checkbox for one register, or for all those of a group. Those without their folder cannot be searched. */
  box(registers, name) {
    const ids = registers.filter(r => r.exists).map(r => r.id), chosen = ids.filter(id => app.selection.has(id)).length;
    const box = el('input', { type: 'checkbox', 'aria-label': t('Choose {title}', { title: name }), 'data-key': `box-${name}-${ids[0]}`, 'data-register': registers.length === 1 ? ids[0] : null, onclick: e => { this.shift = e.shiftKey; }, disabled: !ids.length, checked: ids.length > 0 && chosen === ids.length, onchange: () => {
      for (const id of this.range(ids)) if (box.checked) app.selection.add(id); else app.selection.delete(id);
      this.drawList();
    } });
    box.indeterminate = chosen > 0 && chosen < ids.length;
    return el('label.pick', {}, box);
  }

  // With Shift, all those between the last box and this one.
  range(ids) {
    const order = [...this.list.querySelectorAll('li [data-register]')].map(n => n.dataset.register), from = order.indexOf(this.lastBox), to = order.indexOf(ids[0]);
    if (ids.length === 1) this.lastBox = ids[0];
    return this.shift && ids.length === 1 && from >= 0 ? order.slice(Math.min(from, to), Math.max(from, to) + 1) : ids;
  }

  drawChosen() {
    const count = app.selection.size;
    this.bar.hidden = !selecting;
    if (!selecting) return;
    const hidden = count - this.shown.filter(r => app.selection.has(r.id)).length;
    fill(this.bar, el('span.grow', { role: 'status' }, count ? tn(count, '{count} register chosen', '{count} registers chosen') : t('Tick the registers, or a whole group.'), hidden > 0 && `. ${t('Not visible with these filters: {count}.', { count: hidden })}`),
      hidden > 0 && el('button.b.plain', { type: 'button', onclick: () => this.showAll() }, t('Show them all')),
      count > 0 && el('button.b.plain', { type: 'button', onclick: () => { app.selection.clear(); this.drawList(); this.nearest('input')?.focus(); } }, t('Clear')),
      count > 0 && el('button.b', { type: 'button', onclick: () => removeMany(this.registers.filter(r => app.selection.has(r.id)), async () => { app.selection.clear(); selecting = false; await this.refresh(); }) }, icon('remove'), t('Take off the list')),
      el('button.b.main', { type: 'button', disabled: !count, onclick: () => { selecting = false; location.hash = '#search'; } }, icon('search'), t('Search for surnames')));
  }

  /** In the row of the last box that was ticked, or in the first one. */
  nearest(what) {
    const rows = [...this.list.querySelectorAll('li')].filter(n => $(what, n));
    return $(what, rows.find(n => $(`[data-register="${this.lastBox}"], a[href="#register/${this.lastBox}"]`, n)) ?? rows[0] ?? this.list);
  }

  keyPressed(event) {
    if (event.key !== 'Escape' || !selecting) return false;
    selecting = false; app.selection.clear(); this.draw(); (this.nearest('a') ?? $('h1', this.view)).focus();
    return true;
  }
}

// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The form to search for surnames, in one register or in many: who reads the pages, what would be sent, and the button to send it.
import { el, fill, icon } from './dom.js';
import { t, tn, usd } from './text.js';
import { act, call, explain } from './api.js';
import { app, poll, saveSettings } from './state.js';
import { SERVICES, keyForm, problemText, readiness } from './services.js';

const PARTICLES = /^(d[aei]?|del|dell[aeo]?|degli|dei|dal|dall[ao]|l[aeio]|san|santa|van|von)$/i;

const NEEDED = ['install', 'sign_in', 'no_key', 'bad_key', 'no_model', 'no_credit'];  // without these a search cannot begin

export class SearchForm {
  /** `registers` are IDs, `draft` is where what the user writes is kept (see app.drafts), and `onstart` runs once the search has begun. */
  constructor({ registers, draft, onstart }) {
    Object.assign(this, { registers, draft, onstart, asked: 0 });
    this.build();
  }

  build() {
    this.sure = new Set();  // names with a space that the user confirmed
    const { settings, services } = app.state, draft = app.drafts.get(this.draft) ?? {};
    const select = options => el('select', {}, options.map(([value, text]) => el('option', { value }, text)));
    this.names = el('input', { placeholder: 'Rossi, De Luca', autocomplete: 'off', spellcheck: false });
    this.service = select(Object.keys(SERVICES).filter(s => services.includes(s)).map(s => [s, SERVICES[s]().name]));
    this.depth = select([['full', t('Full, with a second reading')], ['quick', t('Quick, to check by eye')]]);
    this.pages = el('input', { placeholder: t('All') });
    this.model = el('select');
    this.limit = el('input', { type: 'number', min: 0, step: 'any', value: settings.max_cost, oninvalid: () => { this.how.open = true; } });  // a field that is wrong must be seen
    this.highlight = el('input', { type: 'checkbox', checked: settings.highlight });
    this.limitLabel = el('label', {}, t('Spending limit (USD)'), this.limit);
    this.pagesLabel = el('label', {}, t('Pages'), this.pages);
    this.wrongPages = el('p.problem', { id: 'wrong-pages', role: 'alert', hidden: true });
    this.recent = el('div.chips');
    this.plan = el('div', { 'aria-live': 'polite' });
    this.send = el('button.b.main', { disabled: true }, icon('search'), el('span', {}, t('Search')));
    this.summary = el('summary');
    this.how = el('details.how', {}, this.summary, el('div.stack', {}, el('div.fields', {}, el('label', {}, t('Read by'), this.service), el('label', {}, t('Model'), this.model), el('label.wide', {}, t('Type of search'), this.depth), this.pagesLabel, this.limitLabel), this.wrongPages,
      el('label.check', {}, this.highlight, t('Highlight the names on the page')), el('a.what', { href: '#readers' }, t('Set up who reads the pages'))));
    this.node = el('form.stack', { onsubmit: e => { e.preventDefault(); this.start(); } },
      el('label', {}, t('Surnames'), ' ', el('small', {}, t('separated by commas')), this.names), this.recent, this.how, el('div.sending', {}, this.plan, this.send));
    this.write({ surnames: draft.surnames ?? [], reader: draft.reader ?? settings.service, pages: draft.pages ?? '', quick: draft.quick ?? settings.quick });

    this.names.addEventListener('input', () => { this.changed(); this.drawRecent(); });
    this.pages.addEventListener('input', () => this.changed());
    this.service.addEventListener('change', () => { this.setService(); this.changed(); });
    this.model.addEventListener('change', () => this.changed());
    this.depth.addEventListener('change', () => { this.changed(); saveSettings({ quick: this.depth.value === 'quick' }); });
    this.highlight.addEventListener('change', () => { this.changed(); saveSettings({ highlight: this.highlight.checked }); });
    this.how.addEventListener('toggle', () => { if (this.how.open) this.loadModels(); });
    call('recent_surnames').then(names => { this.known = names; this.drawRecent(); }, () => {});
  }

  /** Other registers, with what is already written in the form. */
  setRegisters(registers) { this.registers = registers; this.changed(); }

  /** Put a request in the fields. */
  write({ surnames, reader = app.state.settings.service, pages = '', quick = app.state.settings.quick }) {
    const [service, ...model] = reader.split(':');
    this.names.value = surnames.join(', ');
    this.service.value = service;
    this.setService(model.join(':'));
    this.pages.value = pages;
    this.depth.value = quick ? 'quick' : 'full';
    this.changed();
    this.drawRecent();
  }

  /** Put a request in the fields, ready to be sent. The user still sees what will be sent before sending it. */
  prefill(request) {
    this.write(request);
    this.names.focus({ preventScroll: true });
    this.eager = request.surnames.length > 0;  // the button takes the focus as soon as it can be pressed
  }

  setService(model = '') {
    this.limitLabel.hidden = !app.state.limited.includes(this.service.value);  // a subscription has no price
    fill(this.model, el('option', { value: '' }, this.service.value === 'ollama' ? t('Choose…') : t('Recommended')), model && el('option', { value: model }, model));
    this.model.value = model;
    if (this.how.open || this.service.value === 'ollama') this.loadModels();
  }

  async loadModels() {
    const service = this.service.value;
    if (this.loaded === service && this.model.options.length > 2) return;
    this.loaded = service;
    let models;
    try { models = await call('models', { service }); } catch { return; }  // the recommended one is still there
    if (service !== this.service.value) return;
    const chosen = this.model.value;
    fill(this.model, this.model.options[0], models.map(m => el('option', { value: m.name }, m.description && m.description !== m.name ? `${m.description} (${m.name})` : m.name)));
    if (chosen && !models.some(m => m.name === chosen)) this.model.append(el('option', { value: chosen }, chosen));
    this.model.value = chosen;
  }

  // Surnames searched for lately, one click away.
  drawRecent() {
    const written = this.typed(), left = (this.known ?? []).filter(n => !written.some(w => w.toLowerCase() === n.toLowerCase())).slice(0, 6);
    fill(this.recent, left.map(name => el('button', { type: 'button', 'aria-label': t('Add {name}', { name }), onclick: () => { this.names.value = [...this.typed(), name].join(', '); this.changed(); this.drawRecent(); this.names.focus(); } }, icon('plus'), name)));
  }

  /** "rossi, de luca" becomes Rossi and De Luca: it is how they will be shown everywhere. */
  typed() { return this.names.value.split(',').map(s => s.trim()).filter(Boolean).map(name => name === name.toLowerCase() ? name.replace(/(^|[\s'’])\p{L}/gu, first => first.toUpperCase()) : name); }

  request() {
    const model = this.model.value, pages = this.registers.length === 1 ? this.pages.value : '';
    return { registers: this.registers, surnames: this.typed(), reader: this.service.value + (model ? `:${model}` : ''), pages, quick: this.depth.value === 'quick', highlight: this.highlight.checked };
  }

  keepDraft() {
    const { surnames, reader, pages, quick } = this.request();
    app.drafts.set(this.draft, { ...app.drafts.get(this.draft), surnames, reader, pages, quick });
  }

  // Any change makes the plan old: the button does not send anything until the new one is there.
  changed() {
    this.eager = false;
    this.showWrongPages('');
    this.send.disabled = true;
    this.send.lastChild.textContent = t('Search');
    const quick = this.depth.value === 'quick';
    this.highlight.disabled = quick;
    this.pagesLabel.hidden = this.registers.length > 1;
    this.agreed = null;
    fill(this.summary, el('span.grow', {}, [SERVICES[this.service.value]().name, quick ? t('quick search') : t('full search'), this.registers.length === 1 && (this.pages.value.trim() ? `${t('pages')} ${this.pages.value.trim()}` : t('all pages'))].filter(Boolean).join(', ')), el('b', {}, t('Change')));
    this.keepDraft();
    clearTimeout(this.timer);
    const mine = ++this.asked;
    if (!this.typed().length) { fill(this.plan); return; }
    this.timer = setTimeout(() => this.askPlan(mine), 350);
  }

  // Beside the field, and not where the answer usually is, which may be out of sight.
  showWrongPages(text) {
    this.wrongPages.hidden = !text;
    fill(this.wrongPages, text);
    this.pages.setAttribute('aria-invalid', String(Boolean(text)));
    if (text) { this.pages.setAttribute('aria-describedby', 'wrong-pages'); this.how.open = true; } else this.pages.removeAttribute('aria-describedby');
  }

  // What does not look like a surname: it is asked before anything can be sent.
  doubt() {
    const short = this.typed().find(name => (name.match(/\p{L}/gu) ?? []).length < 3);
    if (short) return el('div.note.warn', {}, t('“{name}” is too short: a surname needs at least three letters.', { name: short }));
    const long = this.typed().find(name => name.length > 60);
    if (long) return el('div.note.warn', {}, t('“{name}” is too long to be a surname. Separate the surnames with commas.', { name: `${long.slice(0, 30)}…` }));
    const odd = this.typed().find(name => /[^\p{L}\p{M}\s'’.-]/u.test(name));
    if (odd) return el('div.note.warn', {}, t('“{name}” has something that is not a letter. Write only surnames, separated by commas.', { name: odd }));
    const name = this.typed().find(s => s.includes(' ') && !PARTICLES.test(s.split(' ')[0]) && !this.sure.has(s));
    if (!name) return null;
    const words = name.split(/\s+/), put = (...instead) => { this.names.value = this.typed().flatMap(s => s === name ? instead : [s]).join(', '); this.changed(); this.names.focus(); };
    return el('div.note.warn.stack', {}, el('p', {}, t('Is “{name}” one surname? Given names must be left out.', { name })), el('div.row', {},
      el('button.b', { type: 'button', onclick: () => put(words.at(-1)) }, t('Search only for {name}', { name: words.at(-1) })),
      el('button.b', { type: 'button', onclick: () => put(...words) }, t('They are {count} surnames', { count: words.length })),
      el('button.b', { type: 'button', onclick: () => { this.sure.add(name); this.changed(); this.names.focus(); } }, t('It is one surname'))));
  }

  async askPlan(mine) {
    if (!this.node.isConnected) return;  // the user has gone elsewhere
    const doubt = this.doubt();
    if (doubt) { fill(this.plan, doubt); return; }
    const request = this.request();
    let plan;
    try { plan = await call('plan', request); } catch (error) {
      if (mine !== this.asked) return;
      const pages = ['bad_page_list', 'bad_pages'].includes(error.code);
      if (pages) this.showWrongPages(explain(error));
      fill(this.plan, !pages && el('div.note.warn', {}, explain(error)));
      return;
    }
    if (mine !== this.asked) return;
    const to = SERVICES[this.service.value]().to;
    if (plan.needs_key) { fill(this.plan, el('div.note.stack', {}, el('p', {}, t('OpenRouter needs an API key.'), ' ', el('a', { href: '#readers' }, t('Other ways to read the pages'))), keyForm(() => { this.changed(); this.names.focus(); }))); return; }
    if (!plan.pages) { fill(this.plan, el('div.note', {}, plan.already_read ? t('These pages were already read for these surnames.') : t('There is nothing to read in these registers.'))); return; }
    const warning = el('div.note.warn', { hidden: true });
    fill(this.plan, el('div.note.stack', {}, this.planText(plan, to)), warning);
    this.send.lastChild.textContent = to ? tn(plan.pages, 'Send {count} page to {recipient}', 'Send {count} pages to {recipient}', { recipient: to }) : tn(plan.pages, 'Search in {count} page', 'Search in {count} pages');
    this.agreed = plan.id;
    this.send.disabled = false;
    if (this.eager) { this.eager = false; this.send.focus({ preventScroll: true }); }
    readiness(this.service.value).then(r => { if (mine === this.asked && !r.ready) { warning.hidden = false; this.send.disabled = NEEDED.includes(r.problem); fill(warning, problemText(r), ' ', el('a', { href: '#readers' }, t('Set up who reads the pages'))); } });
  }

  planText(p, to) {
    const lines = [to ? tn(p.pages, '{recipient} will receive the image of {count} page.', '{recipient} will receive the images of {count} pages.', { recipient: to }) : t('The pages stay on this computer.')];
    if (p.registers > 1) lines.push(t('They come from {count} registers, read one after the other.', { count: p.registers }));
    if (p.left_out) lines.push(tn(p.left_out, '{count} register is left out, because its folder is missing.', '{count} registers are left out, because their folders are missing.'));
    if (p.unreadable) lines.push(tn(p.unreadable, '{count} register is left out, because its images cannot be read.', '{count} registers are left out, because their images cannot be read.'));
    if (p.already_read) lines.push(tn(p.already_read, '{count} page was already read for these surnames.', '{count} pages were already read for these surnames.'));
    if (p.subscription) lines.push(t('It uses the quota of your subscription, and pauses at {limit}%.', { limit: Math.round(p.pause_at * 100) }));
    else if (p.billed_to) lines.push(t('It will be charged to your API account, because {name} is set.', { name: p.billed_to }), !p.spending_limit && t('It does not say how much it charges, so no spending limit is possible.'));
    else if (p.usd_search !== null && p.usd_per_flagged_page === 0) lines.push(t('About {search}.', { search: usd(p.usd_search) }));
    else if (p.usd_search !== null) lines.push(t('About {search}, plus {reading} for each page to read again.', { search: usd(p.usd_search), reading: usd(p.usd_per_flagged_page) }));
    else if (to) lines.push(t('The cost of this model is unknown.'));
    if (!p.measured) lines.push(t('This model was never measured: it may miss more names.'));
    return [el('p', {}, t('Surnames to search for:'), ' ', el('span.chips.still', {}, p.surnames.map(s => el('span', {}, s)))), el('p', {}, lines.filter(Boolean).join(' '))];
  }

  async start() {
    if (this.send.disabled || !this.agreed) return;
    this.send.disabled = true;
    const max_cost = Number(this.limit.value) || 0;
    if (await act('search', { plan: this.agreed, max_cost }) === undefined) { this.names.focus(); this.changed(); this.eager = true; return; }  // a new plan, for another try
    if (max_cost !== app.state.settings.max_cost) await saveSettings({ max_cost });
    app.drafts.delete(this.draft);
    await poll();
    this.onstart();
  }
}

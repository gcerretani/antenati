// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Searching for surnames in a register: the form, what would be sent, how it goes and how it ended.
import { $, el, fill, icon } from '../dom.js';
import { countPages, t, tn, time, usd } from '../text.js';
import { act, call, explain } from '../api.js';
import { progress } from '../widgets.js';
import { app, cancel, poll, saveSettings } from '../state.js';
import { SERVICES, keyForm, problemText, readiness } from '../services.js';

const PARTICLES = /^(d[aei]?|del|dell[aeo]?|degli|dei|dal|dall[ao]|l[aeio]|san|santa|van|von)$/i;

export class SearchPanel {
  constructor(screen) {
    this.screen = screen;
    this.node = el('div.stack');
    this.asked = 0;
    this.form = null;
    this.draw();
  }

  get job() { const job = app.jobs.search; return job?.register === this.screen.data.id ? job : null; }

  draw() {
    const { job } = this;
    if (job?.state === 'running') { fill(this.node, this.running(job)); this.update(job); return; }
    if (!this.form) this.buildForm();
    fill(this.node, job && this.outcome(job), this.unfinished(), this.box);
  }

  // While it runs

  running(job) {
    this.bar = progress(job);
    this.found = el('p.soft');
    this.stop = el('button.b', { type: 'button', onclick: () => { this.stop.disabled = true; cancel('search'); } }, icon('stop'), t('Stop'));
    return el('div.panel.stack', { 'data-running': true }, el('h2', {}, t('Searching for {names}', { names: job.request.surnames.join(', ') })), this.bar.bar, el('p', {}, this.bar.text), this.found, el('div', {}, this.stop));
  }

  /** Answers whether the search has just begun or ended. */
  update(job) {
    const changed = Boolean($('[data-running]', this.node)) !== (job.state === 'running');
    if (changed) { this.form = null; fill(this.node, job.state === 'running' ? this.running(job) : null); if (job.state !== 'running') this.draw(); }
    if (job.state !== 'running') return changed;
    this.bar.update(job);
    this.stop.disabled = job.stopping;
    this.found.textContent = job.stopping ? t('Waiting for the pages already sent.') : job.waiting_until ? t('Quota almost used up: it resumes by itself on {time}.', { time: time(job.waiting_until * 1000) })
      : [tn(job.found, '{count} result', '{count} results'), job.cost_usd > 0 && usd(job.cost_usd)].filter(Boolean).join(', ');
    return changed;
  }

  // How it ended

  outcome({ error, result: r, request, done }) {
    if (error) return el('div.note.bad', { role: 'status' }, explain(error));
    const total = r.confirmed + r.similar + r.to_check, read = done - r.unread, spent = r.cost_usd > 0 && t('Spent: {cost}.', { cost: usd(r.cost_usd) });
    const parts = [r.confirmed && t('{count} read twice', { count: r.confirmed }), r.similar && t('{count} similar', { count: r.similar }), r.to_check && t('{count} seen only once', { count: r.to_check })].filter(Boolean).join(', ');
    const found = total ? `${tn(total, '{count} result', '{count} results')}: ${parts}.` : read > 0 && tn(read, '{names} not seen in the page read. It may have been missed.', '{names} not seen in the {count} pages read. It may have been missed.', { names: request.surnames.join(', ') });
    const stop = r.stopped && ({ cancelled: t('Search stopped.'), spending_limit: t('Spending limit reached.'), quota: t('The quota is almost used up: a search would wait for its renewal.') }[r.stopped.code] ?? explain({ code: r.stopped.code, message: r.stopped.message }));
    const why = r.complete ? null : stop ?? t('Some pages could not be read: {details}', { details: r.reason ?? '' });
    return el('div', { class: r.complete ? (total ? 'note good' : 'note') : 'note warn', role: 'status' }, el('p', {}, [why, found, spent].filter(Boolean).join(' ')),
      r.complete && request.quick && r.to_check > 0 && el('div', {}, el('button.b', { type: 'button', onclick: () => this.prefill({ ...request, quick: false }) }, t('Read these pages again'))),
      r.complete && !total && el('div', {}, el('button.b', { type: 'button', onclick: () => { this.prefill({ ...request, surnames: [] }); } }, t('Try another spelling'))));
  }

  // A search that did not reach the end, even if the app was closed in the meantime.
  unfinished() {
    const request = this.screen.data.results.unfinished;
    if (!request || !this.screen.data.exists) return null;
    const drop = async () => { if (await act('drop_request', { register: this.screen.data.id }) !== undefined) { this.screen.data.results.unfinished = null; this.draw(); this.screen.drawSide(); } };
    return el('div.note.warn', {}, tn(countPages(request.pages), 'The search for {names} is not finished: {count} page is still to be read.', 'The search for {names} is not finished: {count} pages are still to be read.', { names: request.surnames.join(', ') }),
      el('div.row', {}, el('button.b', { type: 'button', onclick: () => this.prefill(request) }, t('Continue')), el('button.b.plain', { type: 'button', onclick: drop }, t('Leave it'))));
  }

  // The form

  buildForm() {
    const { settings, services } = app.state, draft = app.drafts.get(this.screen.data.id) ?? {};
    const select = options => el('select', {}, options.map(([value, text]) => el('option', { value }, text)));
    this.names = el('input', { placeholder: 'Rossi, De Luca', autocomplete: 'off', spellcheck: false });
    this.service = select(Object.keys(SERVICES).filter(s => services.includes(s)).map(s => [s, SERVICES[s]().name]));
    this.depth = select([['full', t('Full, with a second reading')], ['quick', t('Quick, to check by eye')]]);
    this.pages = el('input', { placeholder: t('All') });
    this.model = el('select');
    this.limit = el('input', { type: 'number', min: 0, step: .1, value: settings.max_cost });
    this.highlight = el('input', { type: 'checkbox', checked: settings.highlight });
    this.limitLabel = el('label', {}, t('Spending limit (USD)'), this.limit);
    this.recent = el('div.chips');
    this.plan = el('div', { 'aria-live': 'polite' });
    this.send = el('button.b.main', { disabled: true }, icon('search'), el('span', {}, t('Search')));
    this.summary = el('summary');
    this.how = el('details.how', {}, this.summary, el('div.stack', {}, el('div.fields', {}, el('label', {}, t('Read by'), this.service), el('label', {}, t('Model'), this.model), el('label.wide', {}, t('Type of search'), this.depth), el('label', {}, t('Pages'), this.pages), this.limitLabel),
      el('label.check', {}, this.highlight, t('Highlight the names on the page')), el('a', { href: '#readers' }, t('Set up who reads the pages'))));
    this.form = el('form.stack', { onsubmit: e => { e.preventDefault(); this.start(); } },
      el('label', {}, t('Surnames'), ' ', el('small', {}, t('separated by commas')), this.names), this.recent, this.how, el('div.sending', {}, this.plan, this.send));
    this.box = el('details.panel', {}, el('summary', {}, el('h2', {}, t('Search for surnames'))), this.form);
    this.write({ surnames: draft.surnames ?? [], reader: draft.reader ?? settings.service, pages: draft.pages ?? '', quick: draft.quick ?? settings.quick });
    this.box.open = draft.open ?? !this.screen.findings.length;

    this.names.addEventListener('input', () => { this.changed(); this.drawRecent(); });
    this.pages.addEventListener('input', () => this.changed());
    this.service.addEventListener('change', () => { this.setService(); this.changed(); });
    this.model.addEventListener('change', () => this.changed());
    this.depth.addEventListener('change', () => { this.changed(); saveSettings({ quick: this.depth.value === 'quick' }); });
    this.highlight.addEventListener('change', () => { this.changed(); saveSettings({ highlight: this.highlight.checked }); });
    this.box.addEventListener('toggle', () => this.keepDraft());
    this.how.addEventListener('toggle', () => { if (this.how.open) this.loadModels(); });
    call('recent_surnames').then(names => { this.known = names; this.drawRecent(); }, () => {});
  }

  /** Put a request in the fields. */
  write({ surnames, reader = app.state.settings.service, pages = '', quick = app.state.settings.quick }) {
    const [service, ...model] = reader.split(':');
    this.names.value = surnames.join(', ');
    this.service.value = service;
    this.setService(model.join(':'));
    this.pages.value = pages;
    this.depth.value = quick ? 'quick' : 'full';
    this.changed();
  }

  /** Open the form with a request in it. The user still sees what will be sent before sending it. */
  prefill(request) {
    this.write(request);
    this.box.open = true;
    this.box.scrollIntoView({ block: 'nearest' });
    (request.surnames.length ? this.send : this.names).focus({ preventScroll: true });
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
    fill(this.recent, left.map(name => el('button', { type: 'button', onclick: () => { this.names.value = [...written, name].join(', '); this.changed(); this.drawRecent(); } }, icon('plus'), name)));
  }

  typed() { return this.names.value.split(',').map(s => s.trim()).filter(Boolean); }

  request() {
    const model = this.model.value;
    return { register: this.screen.data.id, surnames: this.typed(), reader: this.service.value + (model ? `:${model}` : ''), pages: this.pages.value, quick: this.depth.value === 'quick', highlight: this.highlight.checked };
  }

  keepDraft() {
    const { surnames, reader, pages, quick } = this.request();
    app.drafts.set(this.screen.data.id, { surnames, reader, pages, quick, open: this.box.open });
  }

  // Any change makes the plan old: the button does not send anything until the new one is there.
  changed() {
    this.send.disabled = true;
    this.send.lastChild.textContent = t('Search');
    const quick = this.depth.value === 'quick';
    this.highlight.disabled = quick;
    fill(this.summary, el('span.grow', {}, [SERVICES[this.service.value]().name, quick ? t('quick search') : t('full search'), this.pages.value.trim() ? `${t('pages')} ${this.pages.value.trim()}` : t('all pages')].join(', ')), el('b', {}, t('Change')));
    if (this.box) this.keepDraft();
    clearTimeout(this.timer);
    const mine = ++this.asked;
    if (!this.typed().length) { fill(this.plan); return; }
    this.timer = setTimeout(() => this.askPlan(mine), 350);
  }

  async askPlan(mine) {
    const request = this.request();
    let plan;
    try { plan = await call('plan', request); } catch (error) { if (mine === this.asked) fill(this.plan, el('div.note.warn', {}, explain(error))); return; }
    if (mine !== this.asked) return;
    const to = SERVICES[this.service.value]().to;
    if (plan.needs_key) { fill(this.plan, el('div.note.stack', {}, el('p', {}, t('OpenRouter needs an API key.'), ' ', el('a', { href: '#readers' }, t('Other ways to read the pages'))), keyForm(() => { this.changed(); this.names.focus(); }))); return; }
    if (!plan.pages) { fill(this.plan, el('div.note', {}, t('These pages were already read for these surnames.'))); return; }
    const warning = el('div.note.warn', { hidden: true });
    fill(this.plan, el('div.note.stack', {}, this.planText(plan, to)), warning);
    this.send.lastChild.textContent = to ? tn(plan.pages, 'Send {count} page to {recipient}', 'Send {count} pages to {recipient}', { recipient: to }) : tn(plan.pages, 'Search in {count} page', 'Search in {count} pages');
    this.send.disabled = false;
    readiness(this.service.value).then(r => { if (mine === this.asked && !r.ready) { warning.hidden = false; fill(warning, problemText(r), ' ', el('a', { href: '#readers' }, t('Set up who reads the pages'))); } });
  }

  planText(p, to) {
    const odd = p.surnames.filter(s => s.includes(' ') && !PARTICLES.test(s.split(' ')[0]));
    const lines = [to ? tn(p.pages, '{recipient} will receive the image of {count} page.', '{recipient} will receive the images of {count} pages.', { recipient: to }) : t('The pages stay on this computer.')];
    if (p.already_read) lines.push(tn(p.already_read, '{count} page was already read for these surnames.', '{count} pages were already read for these surnames.'));
    if (p.subscription) lines.push(t('It uses the quota of your subscription, and pauses at {limit}%.', { limit: Math.round(p.pause_at * 100) }));
    else if (p.billed_to) lines.push(t('It will be charged to your API account, because {name} is set.', { name: p.billed_to }), !p.spending_limit && t('It does not say how much it charges, so no spending limit is possible.'));
    else if (p.usd_search !== null && p.usd_per_flagged_page === 0) lines.push(t('About {search}.', { search: usd(p.usd_search) }));
    else if (p.usd_search !== null) lines.push(t('About {search}, plus {reading} for each page to read again.', { search: usd(p.usd_search), reading: usd(p.usd_per_flagged_page) }));
    else if (to) lines.push(t('The cost of this model is unknown.'));
    if (!p.measured) lines.push(t('This model was never measured: it may miss more names.'));
    return [el('p', {}, t('Surnames to search for:'), ' ', el('span.chips.still', {}, p.surnames.map(s => el('span', {}, s)))),
      odd.length > 0 && el('p.problem', {}, t('Is “{name}” one surname? Given names must be left out, and surnames separated by commas.', { name: odd[0] })), el('p', {}, lines.filter(Boolean).join(' '))];
  }

  async start() {
    if (this.send.disabled) return;
    this.send.disabled = true;
    const max_cost = Number(this.limit.value) || 0;
    if (await act('search', { ...this.request(), max_cost }) === undefined) { this.send.disabled = false; return; }
    if (max_cost !== app.state.settings.max_cost) await saveSettings({ max_cost });
    app.drafts.delete(this.screen.data.id);
    this.screen.known = new Set(this.screen.findings.map(f => f.id));
    await poll();
    this.screen.side.scrollTop = 0;
  }
}

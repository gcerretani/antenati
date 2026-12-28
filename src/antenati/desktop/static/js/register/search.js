// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Searching in the register on screen: the form, how it goes, how it ended, and what is left to do.
import { $, el, fill, icon } from '../dom.js';
import { countPages, t, tn, time, usd } from '../text.js';
import { act, explain } from '../api.js';
import { progress } from '../widgets.js';
import { app, cancel, isRunning, isWaiting } from '../state.js';
import { SearchForm } from '../search_form.js';

export class SearchPanel {
  constructor(screen) {
    this.screen = screen;
    this.node = el('div.stack');
    this.draw();
  }

  get id() { return this.screen.data.id; }

  draw() {
    if (isRunning('search', this.id)) { this.form = null; fill(this.node, this.running(app.jobs.search)); return; }
    if (isWaiting('search', this.id)) { this.form = null; fill(this.node, this.waiting()); return; }
    if (!this.form) this.build();
    const last = app.outcomes.get(this.id), rest = this.unfinished();
    const told = last && this.outcome(last);
    if (told && rest) told.append(...rest);  // one message, not two
    fill(this.node, told ?? (rest && el('div.note.warn', {}, rest)), this.box);
  }

  build() {
    this.form = new SearchForm({ registers: [this.id], draft: this.id, onstart: () => {
      this.screen.known = new Set(this.screen.findings.map(f => f.id));
      app.outcomes.delete(this.id);
      this.draw();
      this.screen.drawSide();
      this.screen.side.scrollTop = 0;
      this.stop?.focus({ preventScroll: true });
    } });
    this.box = el('details.panel', { ontoggle: () => app.drafts.set(this.id, { ...app.drafts.get(this.id), open: this.box.open }) }, el('summary', {}, el('h2', {}, t('Search for surnames'))), this.form.node);
    this.box.open = app.drafts.get(this.id)?.open ?? !this.screen.findings.length;
  }

  /** Open the form with a request in it. */
  prefill(request) {
    this.box.open = true;
    this.form.prefill(request);
    this.box.scrollIntoView({ block: 'nearest' });
  }

  // While it runs

  running(job) {
    this.bar = progress(job, t('Searching for {names}', { names: job.request.surnames.join(', ') }));
    this.found = el('p.soft');
    this.stop = el('button.b', { type: 'button', onclick: () => { if (this.stop.ariaDisabled !== 'true') { this.stop.ariaDisabled = 'true'; cancel('search'); } } }, icon('stop'), t('Stop'));
    return el('div.panel.stack', { 'data-running': true }, el('h2', {}, t('Searching for {names}', { names: job.request.surnames.join(', ') })), this.bar.bar, el('p', {}, this.bar.text), this.found, el('div', {}, this.stop));
  }

  /** Answers whether the search has just begun or ended. */
  update(job) {
    const changed = Boolean($('[data-running]', this.node)) !== (job.state === 'running');
    if (changed) { this.form = null; this.draw(); }
    if (job.state !== 'running') return changed;
    this.bar.update(job);
    this.stop.ariaDisabled = String(job.stopping);  // not `disabled`, which would lose the keyboard focus
    this.found.textContent = job.stopping ? t('Waiting for the pages already sent.') : job.waiting_until ? t('Quota almost used up: it resumes by itself on {time}.', { time: time(job.waiting_until * 1000) })
      : [tn(job.found, '{count} result', '{count} results'), job.cost_usd > 0 && usd(job.cost_usd)].filter(Boolean).join(', ');
    return changed;
  }

  waiting() {
    return el('div.panel.stack', { 'data-waiting': true }, el('h2', {}, t('Waiting for its turn')), el('p', {}, t('Another register is being searched. This one comes next, by itself.')),
      el('div', {}, el('button.b', { type: 'button', onclick: async () => { if (await act('leave_queue', { register: this.id }) !== undefined) await this.screen.refresh(); } }, icon('remove'), t('Take it out of the queue'))));
  }

  // How it ended

  outcome({ error, result: r, request, done }) {
    if (error) return el('div.note.bad', { role: 'status' }, explain(error));
    const total = r.confirmed + r.similar + r.to_check, read = done - r.unread, spent = r.cost_usd > 0 && t('Spent: {cost}.', { cost: usd(r.cost_usd) });
    const parts = [r.confirmed && t('{count} read twice', { count: r.confirmed }), r.similar && t('{count} similar', { count: r.similar }), r.to_check && t('{count} seen only once', { count: r.to_check })].filter(Boolean).join(', ');
    const found = total ? `${tn(total, '{count} result', '{count} results')} (${parts}).` : read > 0 && tn(read, '{names} not seen in the page read. It may have been missed.', '{names} not seen in the {count} pages read. It may have been missed.', { names: request.surnames.join(', ') });
    const stop = r.stopped && ({ cancelled: t('Search stopped.'), spending_limit: t('Spending limit reached.'), quota: t('The quota is almost used up: a search would wait for its renewal.') }[r.stopped.code] ?? explain({ code: r.stopped.code, message: r.stopped.message }));
    const fresh = this.screen.findings.filter(f => !this.screen.known.has(f.id)).length;
    const why = r.complete ? null : stop ?? t('Some pages could not be read: {details}', { details: r.reason ?? '' });
    return el('div', { class: r.complete ? (r.confirmed ? 'note good' : 'note') : 'note warn', role: 'status' }, el('p', {}, [why, found, spent].filter(Boolean).join(' ')),
      r.complete && request.quick && r.to_check > 0 && el('div', {}, el('button.b', { type: 'button', onclick: () => this.prefill({ ...request, quick: false }) }, t('Read these pages again'))),
      fresh > 0 && fresh < this.screen.findings.length && !this.screen.filter.fresh && el('div', {}, el('button.b', { type: 'button', onclick: () => { Object.assign(this.screen.filter, { fresh: true, surname: null, todo: false }); this.draw(); this.screen.choose(this.screen.shown()[0]); } }, tn(fresh, 'Look at the new one', 'Look at the {count} new ones'))),
      r.complete && !total && el('div', {}, el('button.b', { type: 'button', onclick: () => { this.prefill({ ...request, surnames: [] }); } }, t('Try another spelling'))));
  }

  // Searches that did not reach the end, even if the app was closed in the meantime.
  unfinished() {
    const { data } = this.screen;
    if (!data.exists || !data.results.unfinished.length) return null;
    const drop = async index => {
      if (await act('drop_request', { register: data.id, index }) === undefined) return;
      data.results.unfinished.splice(index, 1);
      this.draw(); this.screen.drawSide();
    };
    return data.results.unfinished.map((request, index) => {
      const names = request.surnames.join(', ');
      return el('div.unfinished', {}, el('p', {}, tn(countPages(request.pages), 'The search for {names} is not finished: {count} page is still to be read.', 'The search for {names} is not finished: {count} pages are still to be read.', { names })),
        el('div.row', {}, el('button.b', { type: 'button', 'aria-label': `${t('Continue')}: ${names}`, onclick: () => this.prefill(request) }, t('Continue')), el('button.b.plain', { type: 'button', 'aria-label': `${t('Leave it')}: ${names}`, onclick: () => drop(index) }, t('Leave it'))));
    });
  }
}

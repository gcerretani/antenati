// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// One register: results, review or search on the left, the page on the right.
// The page never moves by itself: what changes around it has a fixed height.
import { $, el, fill, icon } from '../dom.js';
import { t, tn } from '../text.js';
import { act, call } from '../api.js';
import { announce, closeToast, iconButton, skeleton, toast } from '../widgets.js';
import { plain } from '../grouping.js';
import { Screen } from '../screen.js';
import { app, isRunning, isWaiting } from '../state.js';
import { SERVICES } from '../services.js';
import { openRegister } from '../registers.js';
import { MARKS, STATUSES, chosenOf, details, markName, markOf, person, short, statusTitle } from './findings.js';
import { drawResults } from './results.js';
import { Review } from './review.js';
import { SearchPanel } from './search.js';
import { Viewer } from './viewer.js';

export class RegisterScreen extends Screen {
  get title() { return this.data?.title ?? 'Antenati'; }
  get findings() { return this.data.results.findings; }
  get pages() { return this.data.page_list; }

  async open(id, wanted) {
    fill(this.view, skeleton());
    this.data = await call('register', { register: id });
    app.lastRegister = id;
    this.finding = null;       // the result chosen in the list, or asked about in the review
    this.page = null;          // the number of the page on screen
    this.judgements = [];      // what can be undone, the last at the end
    this.review = null;        // the review one at a time, when it is open
    this.filter = { surname: null, todo: false, fresh: false, sort: 'status' };  // fresh: only what the last search found
    this.highlight = true;     // whether the names are highlighted
    this.moved = false;        // the user chose what to look at: new results must not change it
    this.known = new Set(this.findings.map(f => f.id));  // to tell the new ones
    this.build();
    this.search = new SearchPanel(this);
    this.filtering = false;    // whether the filters are open
    const surname = wanted?.startsWith('surname:') && this.findings.find(f => plain(f.surname) === plain(wanted.slice(8)))?.surname;  // from the list of surnames
    if (surname) this.filter.surname = surname;
    const first = this.findings.find(f => f.id === wanted) ?? this.shown()[0] ?? null;
    this.drawSide();
    if (first) this.choose(first, { byUser: false }); else this.showPage(this.pages[0]?.number);
  }

  // The parts of the window. They are made once; what is inside them is redrawn when something changes.
  build() {
    this.side = el('div.side');
    this.about = el('div.about');
    this.strip = el('div.strip', { role: 'group', 'aria-label': t('Pages') });
    this.place = el('span.place');
    this.previous = iconButton('back', t('Previous page'), () => this.turn(-1));
    this.next = iconButton('next', t('Next page'), () => this.turn(1));
    this.look = el('button.b.look', { type: 'button', onclick: () => (this.toFind() ? this.findName() : this.viewer.lookNext()) }, icon('target'), el('span'));
    this.toggle = el('button.b', { type: 'button', onclick: () => { this.highlight = !this.highlight; this.drawNames(); }, title: t('Highlight the names on the page'), 'aria-label': t('Highlight the names on the page') }, icon('marker'), el('span', {}, t('Highlight')));
    const stage = el('div.stage', { tabindex: 0, role: 'group', 'aria-label': t('Image of the page. When it is enlarged, the arrows move it.') });
    this.viewer = new Viewer(stage, { onchoose: f => { if (f !== this.finding) this.choose(f); } });
    this.zoom = [iconButton('minus', t('Zoom out'), () => this.viewer.zoom(1 / 1.4)), iconButton('whole', t('Whole page'), () => this.viewer.fit()), iconButton('plus', t('Zoom in'), () => this.viewer.zoom(1.4))];
    fill(this.view, el('div.register', {}, this.side, el('div.viewer', {}, this.about, stage,
      el('div.controls', {}, el('div.turning', {}, this.previous, this.place, this.next), this.strip, el('div.tools', {}, this.look, this.toggle, this.zoom)))));
    // The small pictures are loaded when they come into view: a register may have hundreds of pages.
    this.thumbnails = new IntersectionObserver(entries => {
      for (const { isIntersecting, target } of entries) if (isIntersecting) { target.src = target.dataset.src; this.thumbnails.unobserve(target); }
    }, { root: this.strip, rootMargin: '0px 400px' });
    fill(this.strip, this.pages.map(p => {
      const image = p.exists ? el('img', { 'data-src': `/image/${this.data.id}/${p.number}?width=120`, alt: '' }) : el('span.none');
      if (p.exists) this.thumbnails.observe(image);
      return el('button', { type: 'button', tabindex: -1, 'data-page': String(p.number), onclick: () => { this.moved = true; this.showPage(p.number); } }, image, el('span', {}, String(p.number)));
    }));
  }

  close() { this.thumbnails?.disconnect(); }

  // Results

  /** The results in the order of the list, after its filters. */
  shown() {
    const { surname, todo, fresh, sort } = this.filter;
    const list = this.findings.filter(f => (!surname || f.surname === surname) && (!fresh || !this.known.has(f.id)) && (!todo || markOf(f) !== 'yes' && markOf(f) !== 'no'));
    return sort === 'page' ? list.sort((a, b) => a.page - b.page) : STATUSES.flatMap(s => list.filter(f => f.status === s));
  }

  drawSide() {
    this.side.parentElement?.classList.toggle('reviewing', Boolean(this.review));
    const scroll = this.side.scrollTop;
    if (this.review) this.review.draw(this.side); else drawResults(this);
    this.side.scrollTop = scroll;
    this.drawStrip();
  }

  choose(finding, { byUser = true } = {}) {
    this.finding = finding;
    this.moved ||= byUser;
    this.showPage(finding?.page ?? this.page ?? this.pages[0]?.number);
    if (byUser) this.viewer.reveal();
    this.drawSide();
    if (byUser) $('[aria-current]', this.side)?.scrollIntoView({ block: 'nearest' });
    if (byUser && !this.review && this.side.offsetTop + this.side.offsetHeight <= this.viewer.stage.offsetTop) this.viewer.stage.scrollIntoView({ block: 'nearest' });  // one column: the page is below the list
  }

  step(by) {
    const list = this.shown(), at = list.findIndex(f => f.id === this.finding?.id), f = list[Math.min(list.length - 1, Math.max(0, at + by))];
    if (!f || f === this.finding) return;
    const inList = document.activeElement.closest('.results');
    this.choose(f);
    if (inList) $('[aria-current]', this.side)?.focus();
  }

  /** Write down what the user decided, or remove it if `value` is null. Answers the mark that was there. */
  async mark(finding, value, people = null) {
    const changed = await act('mark', { register: this.data.id, id: finding.id, value, people });
    if (!changed) return undefined;
    finding.marks = changed.marks;
    return changed.previous?.mark ?? null;
  }

  /** Like `mark`, and it can be undone. In the list and in the review the judgements are in one row, the last at the end. */
  async judge(finding, value) {
    const people = chosenOf(finding).map(p => p.id), before = await this.mark(finding, value);
    if (before === undefined) return false;
    this.judgements.push({ id: finding.id, before, people });
    return true;
  }

  /** Ctrl+Z, and the buttons that undo: one judgement at a time, from the last. */
  async undo() {
    const last = this.judgements.pop(), finding = last && this.findings.find(f => f.id === last.id);
    if (!finding) { toast(t('There is nothing to undo.')); return; }
    if (await this.mark(finding, last.before, last.people) === undefined) { this.judgements.push(last); return; }
    if (this.review) this.review.askAgain(last.id); else this.choose(finding);
    toast(t('{name}: judgement undone.', { name: short(finding) }));
  }

  // From the list or the page. The same button again removes the mark.
  async toggleMark(value) {
    const finding = this.finding, wanted = markOf(finding) === value ? null : value;
    if (!await this.judge(finding, wanted)) return;
    this.drawSide(); this.drawAbout();
    $('.which', this.side)?.scrollIntoView({ block: 'nearest' });
    toast(wanted ? `${short(finding)}: ${markName(wanted, finding).toLowerCase()}.` : t('Judgement removed.'), { label: t('Undo the judgement'), run: () => this.undo() });
  }

  markButtons(onmark, { keys = false } = {}) {
    const name = m => markName(m, this.finding);
    return MARKS.map((m, i) => el(`button.b.${m}`, { type: 'button', 'data-key': `mark-${m}`, title: app.state.settings.shortcuts ? `${name(m)} (${i + 1})` : name(m), 'aria-pressed': String(markOf(this.finding) === m), onclick: () => onmark(m) }, name(m), keys && app.state.settings.shortcuts && el('kbd', { 'aria-hidden': 'true' }, String(i + 1))));
  }

  startReview(findings) {
    closeToast();
    this.review = new Review(this, findings);
    this.choose(this.review.finding);
  }
  endReview() {
    this.review = null;
    this.choose(this.finding ?? this.shown()[0] ?? null);
    $('.results [aria-current]', this.side)?.focus();
  }

  // New results, while a search goes on or when it ends: what the user is looking at stays there.
  async refresh() {
    const data = await call('register', { register: this.data.id });
    if (!this.side.isConnected) return;
    this.data = data;
    this.finding = this.findings.find(f => f.id === this.finding?.id) ?? null;
    this.review?.refresh();
    if (!isRunning('search', data.id)) this.search.draw();  // what is still to be read may have changed
    const first = this.shown()[0];
    if (!this.finding && !this.moved && first) this.choose(first, { byUser: false });
    else { this.drawSide(); this.drawAbout(); this.drawNames(); }
  }

  async jobChanged(name, job, change, ended) {
    if (!this.search) return false;
    if (name === 'search' && $('[data-waiting]', this.search.node) && !isWaiting(name, this.data.id) && !isRunning(name, this.data.id)) await this.refresh();  // its turn was cancelled
    if (job.register !== this.data.id) return false;
    if (name === 'download') { if (change === 'ended') openRegister(this.data.id); return false; }
    const began = this.search.update(job);
    if (change !== 'progress') await this.refresh(); else if (began) this.drawSide();
    if (began && change !== 'ended') announce(t('The search has started.'));
    const r = job.result;
    if (change === 'ended') announce([t('The search is finished.'), r && tn(r.confirmed + r.similar + r.to_check, '{count} result', '{count} results')].filter(Boolean).join(' '));
    return !ended || (ended.length === 1 && !job.left.length);
  }

  keyPressed(event) {
    if (!this.viewer) return false;
    if (event.key === 'Escape' && this.review) { this.endReview(); return true; }
    if (this.review?.keyPressed(event)) return true;
    const mark = MARKS[Number(event.key) - 1];
    if (mark && this.finding && (this.review || this.finding.page === this.page)) { if (this.review) this.review.answer(mark); else this.toggleMark(mark); }
    else if (event.key === 'ArrowLeft') this.turn(-1);
    else if (event.key === 'ArrowRight') this.turn(1);
    else if (event.key === 'ArrowUp' && !this.review) this.step(-1);
    else if (event.key === 'ArrowDown' && !this.review) this.step(1);
    else if (event.key.toLowerCase() === 'z' && !this.toFind()) this.viewer.lookNext();  // a key never sends a page
    else return false;
    return true;
  }

  // The page

  turn(by) {
    const page = this.pages[this.pages.findIndex(p => p.number === this.page) + by];
    if (!page) return;
    this.moved = true;
    this.showPage(page.number);
  }

  showPage(number) {
    const at = this.pages.findIndex(p => p.number === number), page = this.pages[at], url = `/image/${this.data.id}/`;
    for (const button of [...this.zoom, this.previous, this.next]) button.setAttribute('aria-disabled', String(!page));
    if (!page) { this.viewer.empty(t('The images are not here.')); this.place.textContent = ''; this.drawAbout(); this.drawNames(); return; }
    const inStrip = this.strip.contains(document.activeElement);
    this.page = number;
    this.viewer.show(page.exists ? `${url}${number}?width=2400` : null, `${url}${number}?width=0`, t('Page {number} of the register', page));
    for (const near of [this.pages[at + 1], this.pages[at - 1]]) if (near?.exists) new Image().src = `${url}${near.number}?width=2400`;  // ready when the user turns the page
    this.place.textContent = t('{number} of {total}', { number, total: this.data.total });
    this.previous.setAttribute('aria-disabled', String(at === 0)); this.next.setAttribute('aria-disabled', String(at === this.pages.length - 1));
    announce(t('Page {number}', { number }));
    this.drawStrip();
    const small = $('[aria-current]', this.strip);
    small?.scrollIntoView({ block: 'nearest', inline: 'center' });
    if (inStrip) small?.focus({ preventScroll: true });
    this.drawAbout(); this.drawNames();
    if (this.review?.away() !== this.wasAway) { this.wasAway = this.review?.away(); if (this.review) this.drawSide(); }
  }

  // The row of small pages: which one is on screen, which ones have results, and which ones nobody has read.
  drawStrip() {
    const read = new Set(Object.values(this.data.results.pages_read).flatMap(ranges => ranges.split(',').filter(Boolean).flatMap(part => { const [a, b = a] = part.split('-').map(Number); return Array.from({ length: b - a + 1 }, (_, i) => a + i); })));
    for (const button of this.strip.children) {
      const number = Number(button.dataset.page), here = this.findings.filter(f => f.page === number), best = STATUSES.find(s => here.some(f => f.status === s));
      const judged = here.length > 0 && here.every(f => markOf(f) === 'yes' || markOf(f) === 'no');
      const look = [here.length, judged, best, read.size > 0 && !read.has(number), number === this.page].join();
      if (button.look === look) continue;  // most of them are as they were
      button.look = look;
      button.className = here.length ? `has ${judged ? 'judged' : best}` : read.size && !read.has(number) ? 'unread' : '';
      const state = here.length ? (judged ? t('All judged') : statusTitle(best)) : read.size && !read.has(number) ? t('Not read yet') : '';
      button.setAttribute('aria-label', [t('Page {number}', { number }), state].filter(Boolean).join(', '));
      button.title = button.getAttribute('aria-label');
      if (number === this.page) button.setAttribute('aria-current', 'page'); else button.removeAttribute('aria-current');
      button.tabIndex = number === this.page ? 0 : -1;  // one stop for the Tab key; the arrows go from page to page
    }
  }

  drawAbout() {
    const { about, page, finding: f } = this;
    about.hidden = Boolean(this.review) || !page;
    if (about.hidden) { fill(about); return; }
    if (!f || f.page !== page) {
      const here = this.findings.filter(x => x.page === page);
      fill(about, el('div.who', {}, el('h2', {}, t('Page {number}', { number: page })), el('p.soft', {}, here.length ? tn(here.length, '{count} result', '{count} results') : t('No result on this page'))),
        el('div.marks', {}, here.slice(0, 3).map(x => el('button.b', { type: 'button', onclick: () => this.choose(x) }, el('span.cutoff', {}, person(x))))));
      return;
    }
    const more = f.acts.length === 1 && f.acts[0].others.length ? `${details(f)}. ${t('With')} ${f.acts[0].others.join(', ')}` : details(f);
    fill(about, el('div.who', {}, el('h2', { title: person(f) }, person(f)), el('p.soft', { title: more }, more)),
      el('div.marks', {}, this.markButtons(m => this.toggleMark(m)), f.url?.startsWith('https://') && iconButton('out', t('See it on the portal'), () => act('open_website', { url: f.url }))));
  }

  // The names on the page. During a review only those of the question, so that nobody judges the wrong word.
  drawNames() {
    const here = this.findings.filter(f => f.page === this.page && f.places?.length && (!this.review || f.id === this.finding?.id));
    this.viewer.names(this.highlight ? here.flatMap(f => f.places.map(box => ({ box, finding: f, name: person(f), current: f.id === this.finding?.id }))) : []);
    this.toggle.setAttribute('aria-pressed', String(this.highlight)); this.toggle.disabled = !here.length;
    const find = this.toFind();
    this.look.ariaDisabled = String(Boolean(find && this.finding_name));  // not `disabled`, which would lose the keyboard focus
    this.look.disabled = !find && (!this.highlight || !here.some(f => f.id === this.finding?.id));
    this.look.title = !find ? `${t('Go to the name')} (Z)` : this.findHint();
    this.look.setAttribute('aria-label', !find ? t('Go to the name') : t('Find the name'));
    this.look.lastChild.textContent = !find ? t('Go to the name') : this.finding_name ? t('Looking for it…') : t('Find the name');
  }

  /** The chosen result is on this page, but nobody has asked where it is written. */
  toFind() { return Boolean(this.finding && this.finding.page === this.page && !this.finding.places?.length && this.pages.find(p => p.number === this.page)?.exists); }
  findHint() {
    const to = SERVICES[this.finding.read_by[0].split(':')[0]]?.().to;
    return to ? t('Sends this page to {recipient} once more, to ask where the name is written', { recipient: to }) : t('Find the name');
  }

  async findName() {
    if (this.finding_name) return;
    const wanted = this.finding;
    this.finding_name = true; this.drawNames(); if (this.review) this.drawSide();
    const found = await act('locate', { register: this.data.id, id: wanted.id });
    this.finding_name = false;
    if (!this.side.isConnected) return;
    if (found) { this.highlight = true; await this.refresh(); } else { this.drawNames(); this.drawSide(); }
    if (this.finding?.id !== wanted.id || this.page !== wanted.page) return;
    if (found) this.viewer.lookNext(); else if (found === false) toast(t('The name could not be found on the page: look for it by eye.'));
  }

  get searching() { return isRunning('search', this.data.id) || isWaiting('search', this.data.id); }
}

// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Add a register: from an address of the portal, or from a folder of this computer.
import { el, fill, icon } from '../dom.js';
import { t, tn } from '../text.js';
import { act, call, explain, openWebsite } from '../api.js';
import { iconButton, link, progress, toast } from '../widgets.js';
import { Screen } from '../screen.js';
import { app, cancel, isRunning, poll, saveSettings } from '../state.js';
import { complete, pagesText } from '../registers.js';

const PORTAL = 'https://antenati.cultura.gov.it/';
const FIELDS = { Titolo: () => t('Year'), Tipologia: () => t('Kind'), Datazione: () => t('Dates'), 'Contesto archivistico': () => t('Archive'), 'Conservato da': () => t('Kept by') };

export class AddScreen extends Screen {
  get title() { return t('Add a register'); }

  async open() {
    this.address = el('input', { type: 'url', placeholder: `${PORTAL}ark:/12657/…`, autocomplete: 'off', spellcheck: false });
    this.found = el('div.stack', { 'aria-live': 'polite' });  // the register behind the address
    this.work = el('div.stack');  // how the downloads go: meanwhile, other registers can be added to the queue
    this.bar = null;
    this.shown = '';  // the address it belongs to
    // It is read as soon as the address is there: no button to press.
    this.address.addEventListener('paste', () => setTimeout(() => this.look()));
    this.address.addEventListener('change', () => this.look());
    this.address.addEventListener('input', () => {
      clearTimeout(this.typing);
      const text = this.address.value.trim();
      if (!text || /^https:\/\/\S+\/ark:\/\d+\/\S+/.test(text)) this.typing = setTimeout(() => this.look(), 900);
    });
    fill(this.view, el('div.page', {}, el('h1', { tabindex: -1 }, t('Add a register')),
      el('form.panel.stack', { onsubmit: e => { e.preventDefault(); this.look(); } }, el('h2', {}, t('From the Portale Antenati')),
        el('label', {}, t('Address of the register'), ' ', el('small', {}, t('Paste it here: copy it from the browser, on the page that shows the images.')), this.address),
        el('div', {}, el('button.b', { type: 'button', onclick: () => openWebsite(PORTAL) }, icon('out'), t('Open the Portale Antenati')), ' ', el('a.b.plain', { href: '#help/find' }, t('How do I find a register on the portal?'))),
        el('small.soft', {}, t('Independent program, not connected to the portal. The images come directly from there to your computer, and its terms of use apply.'), ' ', link(`${PORTAL}note-legali/`, t('Terms of use')))),
      this.found, this.work,
      el('div.panel.stack', {}, el('h2', {}, t('From this computer')), el('p.soft', {}, t('A folder of photos or scans you already have. The files stay where they are.')),
        el('div', {}, el('button.b', { type: 'button', onclick: () => this.addFolder() }, icon('folder'), t('Choose a folder'))))));
    if (isRunning('download')) this.showProgress();
    this.address.focus();
  }

  async addFolder() {
    const id = await act('add_folder');
    if (id) location.hash = `#register/${id}`;
  }

  async look() {
    clearTimeout(this.typing);
    const url = this.address.value.trim();
    if (url === this.shown) return;
    this.shown = url;
    if (!url) { fill(this.found); return; }
    fill(this.found, el('div.panel.loading', {}, el('span.spinner'), el('div', {}, el('b', {}, t('Reading the details of the register…')), el('p.soft', {}, t('The portal may take a few seconds. Nothing is downloaded yet.')))));
    try {
      const register = await call('preview', { url });
      if (url === this.shown) fill(this.found, register.here.length ? this.alreadyHere(url, register) : this.downloadForm(url, register));
    } catch (error) {
      if (url !== this.shown) return;
      const wrong = ['url_trust', 'validation', 'manifest'].includes(error.code);  // asking again would not help
      fill(this.found, el('div.note.bad', {}, explain(error), el('div', {}, wrong ? t('It looks like this: {address}', { address: `${PORTAL}ark:/12657/an_ua19944535/w9DWR8x` })
        : el('button.b', { type: 'button', onclick: () => { this.shown = ''; this.look(); } }, t('Try again')))));
    }
  }

  alreadyHere(url, register) {
    const [mine] = register.here;
    return el('div.panel.stack', {}, el('h2', {}, t('You already have this register')), el('p', {}, `${mine.title}. ${pagesText(mine)}.`), el('p.soft.wrap', {}, mine.folder),
      el('div.row', {}, el('a.b.main', { href: `#register/${mine.id}` }, t('Open the register')),
        mine.total > mine.pages && el('button.b', { type: 'button', onclick: async () => { await complete(mine); if (isRunning('download')) this.showProgress(); } }, icon('download'), tn(mine.total - mine.pages, 'Download the missing page', 'Download the {count} missing pages')),
        el('button.b.plain', { type: 'button', onclick: () => fill(this.found, this.downloadForm(url, register)) }, t('Download another copy'))));
  }

  downloadForm(url, register) {
    const { pages } = register, number = value => el('input', { type: 'number', min: 1, max: pages, value });
    const folder = el('input', { value: app.state.settings.download_folder, readOnly: true }), first = number(1), last = number(pages), names = el('input', { type: 'checkbox' });
    const size = el('select', {}, el('option', { value: '0' }, t('Full size')), el('option', { value: '3000' }, '3000 px'), el('option', { value: '2000' }, '2000 px'));
    const wrong = el('p.problem', { id: 'wrong-range', role: 'alert', hidden: true }), button = el('button.b.main', {}, icon('download'), t('Download')), later = el('small.soft', { hidden: !isRunning('download') }, t('It will begin when the current download ends.'));
    const choose = async () => {
      const chosen = await act('choose_folder');
      if (chosen) { folder.value = chosen; await saveSettings({ download_folder: chosen }); }
    };
    const check = () => {
      const [from, to] = [Number(first.value), Number(last.value)], inside = n => Number.isInteger(n) && n >= 1 && n <= pages;
      const text = !inside(from) || !inside(to) ? t('The register has pages from 1 to {pages}.', { pages }) : from > to ? t('The first page must come before the last one.') : '';
      wrong.hidden = !text; fill(wrong, text);
      for (const field of [first, last]) { field.setAttribute('aria-invalid', String(Boolean(text))); field.setAttribute('aria-describedby', 'wrong-range'); }
      const count = to - from + 1;
      button.lastChild.textContent = text || count === pages ? t('Download') : tn(count, 'Download {count} page', 'Download {count} pages');
      return text ? null : { first: from, last: to };
    };
    for (const field of [first, last]) field.addEventListener('input', check);
    const start = async event => {
      event.preventDefault();
      const range = check();
      if (!range) { first.closest('details').open = true; first.focus(); return; }
      button.disabled = true;
      if (await act('download', { url, folder: folder.value, size: Number(size.value), ...range, descriptive_names: names.checked, title: register.title }) === undefined) { button.disabled = false; return; }
      this.address.value = ''; this.shown = ''; fill(this.found);
      await poll();
      if (isRunning('download')) this.showProgress();
      this.address.focus({ preventScroll: true });
    };
    return el('form.panel.stack', { onsubmit: start, novalidate: true }, el('div', {}, el('h2', {}, register.title), el('p.soft', {}, tn(pages, '{count} page', '{count} pages'))),
      el('dl', {}, register.metadata.filter(m => FIELDS[m.label]).map(m => [el('dt', {}, FIELDS[m.label]()), el('dd', {}, m.value)])),
      el('label', {}, t('Save in'), el('div.row', {}, el('div.grow', {}, folder), el('button.b', { type: 'button', onclick: choose }, t('Change')))),
      el('details', {}, el('summary', {}, t('Options')), el('div.stack', {}, el('div.fields', {}, el('label', {}, t('From page'), first), el('label', {}, t('To page'), last), el('label', {}, t('Image size'), size)), wrong,
        el('label.check', {}, names, t('Add the archive codes to the file names')))),
      el('div.row', {}, button, later));
  }

  showProgress() {
    this.bar = progress(app.jobs.download, t('Downloading'));
    this.stop = iconButton('stop', t('Stop'), () => { this.stop.ariaDisabled = 'true'; cancel('download'); });
    fill(this.stop, icon('stop'), t('Stop'));
    this.stop.classList.remove('icon');
    this.name = el('p'); this.queue = el('div');
    fill(this.work, el('div.panel.stack', {}, el('h2', {}, t('Downloading')), this.name, this.bar.bar, el('p', { 'aria-live': 'off' }, this.bar.text), el('p.soft', {}, t('In the meantime you can use the rest of the app, or add another register.')), this.queue, el('div', {}, this.stop)));
    this.drawQueue(app.jobs.download);
  }

  drawQueue(job) {
    this.name.textContent = job.title;
    const waiting = job.waiting.map(w => w.title);
    if (this.queued === waiting.length && this.queue.firstChild) return;
    this.queued = waiting.length;
    fill(this.queue, waiting.length > 0 && el('details', {}, el('summary', {}, tn(waiting.length, 'Then {count} register', 'Then {count} registers')), el('ul.simple', {}, waiting.map(w => el('li', {}, w)))));
  }

  async jobChanged(name, job, change, ended) {
    if (name !== 'download') return false;
    if (change !== 'ended') {
      if (!this.bar) this.showProgress();
      this.drawQueue(job); this.bar.update(job); this.stop.ariaDisabled = String(job.stopping);
      return true;
    }
    if (isRunning('download')) { if (job.state === 'done' && !job.failed) return true; } else this.bar = null;
    const open = job.register && el(job.state === 'done' && !job.failed ? 'a.b.main' : 'a.b', { href: `#register/${job.register}` }, t('Open the register'));
    const again = job.register ? () => complete({ id: job.register }) : () => { this.shown = ''; this.look(); };
    const reason = job.error ? explain(job.error) : job.failed ? tn(job.failed, '{count} page could not be downloaded.', '{count} pages could not be downloaded.') : t('Download stopped.');
    const told = job.state === 'done' && !job.failed ? el('div.note.good', {}, el('b', {}, job.title), ' ', t('The register is on your computer.'), el('div', {}, open))
      : el('div.note.warn', {}, el('b', {}, job.title), ' ', reason, ' ', job.register && t('What is already here is kept.'), el('div.row', {}, el('button.b.main', { type: 'button', onclick: again }, job.register ? t('Complete the download') : t('Try again')), open));
    if (this.bar) toast(`${job.title}: ${reason}`); else fill(this.work, told);
    return !ended || ended.length === 1;
  }

  close() { clearTimeout(this.typing); this.shown = null; }
}

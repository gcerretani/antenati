// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Who reads the pages: choosing a service and getting it ready.
import { $, el, fill } from '../dom.js';
import { t } from '../text.js';
import { act, openWebsite } from '../api.js';
import { announce } from '../widgets.js';
import { Screen } from '../screen.js';
import { app, saveSettings } from '../state.js';
import { SERVICES, checking, keyForm, keyState, readiness, readinessText } from '../services.js';

export class ReadersScreen extends Screen {
  get title() { return t('Who reads the pages'); }

  async open() { this.draw(); }

  draw() {
    const redrawn = this.view.contains($('.services')), back = app.lastRegister && el('div', {}, el('a.b', { href: `#register/${app.lastRegister}` }, t('Back to the register')));
    // In the order of what people already have, so that most need to read only the first question that fits them.
    const groups = [
      [t('Do you already have a subscription to Claude or ChatGPT?'), ['claude', 'codex']],
      [t('Do you prefer to pay only for what you use?'), ['openrouter']],
      [t('Do you want the pages to stay on your computer?'), ['ollama']],
    ];
    fill(this.view, el('div.page', {},
      el('div.stack', {}, el('h1', { tabindex: -1 }, t('Who reads the pages')), el('p', {}, t('The search uses models that can read old handwriting. Choose who runs them: before each search you will see how many pages are sent, to whom and at what cost.')), el('p.note', {}, t('Not sure? With a Claude or ChatGPT subscription, use that. Otherwise start with OpenRouter: a few dollars are enough for many registers.')), back),
      groups.map(([question, services]) => el('section.services', {}, el('h2', {}, question), services.map(s => this.card(s))))));
    if (redrawn && (document.activeElement === document.body || document.activeElement === $('h1', this.view))) {
      ($('.service.chosen h3', this.view) ?? $('h1', this.view)).focus({ preventScroll: true });
      announce(t('{service} will read the pages.', { service: SERVICES[app.state.settings.service]().name }));
    }  // what was pressed is no longer there
  }

  card(service) {
    const info = SERVICES[service](), chosen = app.state.settings.service === service;
    const tag = el('span.tag', {}, t('Checking…')), status = el('p.soft', { role: 'status' }, checking(service)), extra = el('div.stack'), title = el('h3', { tabindex: -1 }, info.name);
    const show = r => {
      tag.className = r.ready ? 'tag yes' : 'tag'; tag.textContent = r.ready ? t('Ready') : t('To set up');
      status.textContent = readinessText(r);
      status.hidden = status.textContent === t('Ready.');  // the label says it
      const again = async () => { title.focus(); announce(checking(service)); tag.textContent = t('Checking…'); fill(extra); const now = await readiness(service, { again: true }); show(now); announce(`${info.name}: ${readinessText(now)}`); };
      fill(extra,
        service === 'openrouter' && (app.state.keys.openrouter ? keyState(() => this.draw()) : keyForm(async () => { await saveSettings({ service }); this.draw(); })),
        el('div.row', {},
          r.problem === 'sign_in' && app.state.can_sign_in && el('button.b.main', { type: 'button', onclick: async () => { if (await act('sign_in', { service }) !== undefined) status.textContent = t('Complete the sign-in in the window that has opened, then press “Check again”.'); } }, t('Connect your account')),
          r.problem === 'install' && el('button.b', { type: 'button', onclick: () => openWebsite(info.install) }, t('How to install it')),
          service === 'openrouter' && !app.state.keys.openrouter && el('button.b.plain', { type: 'button', onclick: () => openWebsite('https://openrouter.ai/settings/keys') }, t('Get a key')),
          r.problem === 'no_model' && el('button.b', { type: 'button', onclick: () => openWebsite('https://ollama.com/search?c=vision') }, t('See the models')),
          el('button.b.plain', { type: 'button', 'aria-label': `${t('Check again')}: ${info.name}`, onclick: again }, t('Check again'))));
    };
    readiness(service).then(show);
    return el('div.service', { class: chosen ? 'service chosen' : 'service' },
      el('div.row', {}, title, tag, el('span.grow'), chosen ? el('b', {}, t('In use')) : el('button.b', { type: 'button', 'aria-label': `${t('Use this')}: ${info.name}`, onclick: async () => { await saveSettings({ service }); this.draw(); } }, t('Use this'))),
      el('p', {}, info.text, ' ', info.to ? t('The images go to {recipient}.', { recipient: info.to }) : t('The pages stay on this computer.')), status, extra);
  }
}

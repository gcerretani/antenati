// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// About the program.
import { el, fill } from '../dom.js';
import { t } from '../text.js';
import { openWebsite } from '../api.js';
import { link } from '../widgets.js';
import { Screen } from '../screen.js';
import { app, saveSettings } from '../state.js';

export class AboutScreen extends Screen {
  get title() { return t('About'); }

  async open() {
    const { settings, support, update } = app.state;
    const ask = el('input', { type: 'checkbox', checked: settings.ask_support, onchange: () => saveSettings({ ask_support: ask.checked }) });
    const keys = el('input', { type: 'checkbox', checked: settings.shortcuts, onchange: () => saveSettings({ shortcuts: keys.checked }) });
    const language = el('select', { onchange: async () => { await saveSettings({ language: language.value }); location.reload(); } },
      Object.entries({ auto: t('Like the system'), en: 'English', it: 'Italiano', fr: 'Français', es: 'Español' }).map(([value, text]) => el('option', { value, selected: value === settings.language }, text)));
    const theme = el('select', { onchange: async () => { document.documentElement.dataset.theme = theme.value; await saveSettings({ theme: theme.value }); } },
      Object.entries({ auto: t('Like the system'), light: t('Light'), dark: t('Dark') }).map(([value, text]) => el('option', { value, selected: value === settings.theme }, text)));
    fill(this.view, el('div.page', {}, el('h1', { tabindex: -1 }, 'Antenati'), el('p', {}, t('Version {version}', app.state)),
      update && el('div.note.row', {}, el('span.grow', {}, t('Version {version} is available.', update)), el('button.b', { type: 'button', onclick: () => openWebsite(update.url) }, t('Go to the download'))),
      el('p', {}, t('Independent and unofficial program, not connected to the Portale Antenati or the Ministry of Culture.'), ' ', t('The images come directly from the portal to your computer, and do not pass through servers of the project. They remain subject to the terms of use of the portal.'), ' ', link('https://antenati.cultura.gov.it/note-legali/', t('Terms of use'))),
      el('p', {}, t('Free software under the GPL 3 licence or later, distributed without any warranty.'), ' ', link('https://github.com/gcerretani/antenati/blob/master/LICENSE', t('Licence'))),
      el('div.row.links', {}, el('a', { href: '#help' }, t('Guide')), link('https://github.com/gcerretani/antenati/issues', t('Report a problem')), link(support, t('Support the project'))),
      el('div.row', {}, el('label.beside', {}, t('Colours'), theme), el('label.beside', {}, t('Language'), language)),
      el('label.check', {}, keys, t('Use single keys, such as 1, 2, 3 and N, as commands')),
      el('label.check', {}, ask, t('After a useful search, remind me that I can support the project'))));
  }
}

// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Short answers, without leaving the app. "#help/results" opens one of them.
import { $, el, fill } from '../dom.js';
import { t } from '../text.js';
import { link } from '../widgets.js';
import { Screen } from '../screen.js';
import { SHORTCUTS, keyList } from '../shortcuts.js';

const TOPICS = () => ({
  start: [t('How does it work?'), [t('Download a register from the Portale Antenati, or add a folder of photos.'), t('Write the surnames you look for. An artificial intelligence that reads old handwriting looks at every page.'), t('Look at the pages it points out and decide: the last word is always yours.')]],
  results: [t('What do the results mean?'), [t('Read twice: a second reading, made without being told your surnames, found it too. These are the surest.'), t('Similar readings: a surname one letter away. It may be a variant of the time, a misreading or another family.'), t('Seen only once: only the first look saw it. Check it by eye.')]],
  missed: [t('A surname was not found: is it really not there?'), [t('Not necessarily. Models miss names, above all in faded or crowded pages.'), t('Try another spelling, the surname of the husband or wife, or another service.')]],
  cost: [t('How much does it cost?'), [t('With Claude or Codex nothing more than your subscription: the search pauses by itself before using it up.'), t('With OpenRouter about 1.40 USD for 1000 pages, plus the pages read again. You choose the most to spend.'), t('Pages already read are not paid for again.')]],
  privacy: [t('Where do my images go?'), [t('Nowhere, until you press the button that says how many pages are sent and to whom.'), t('Results and judgements stay on this computer. With Ollama the images do too.')]],
  moved: [t('I moved a folder: did I lose the results?'), [t('No. Open the register and press “Find the folder”: results and judgements follow it.')]],
});

export class HelpScreen extends Screen {
  get title() { return t('Guide'); }

  async open(wanted) {
    fill(this.view, el('div.page', {}, el('h1', { tabindex: -1 }, t('Guide')),
      el('div.questions', {}, Object.entries(TOPICS()).map(([key, [question, lines]]) => el('details', { open: key === (wanted ?? 'start'), 'data-topic': key }, el('summary', {}, el('h2', {}, question)), el('ul', {}, lines.map(line => el('li', {}, line)))))),
      el('section.stack', {}, el('h2', {}, t('Keys')), keyList(SHORTCUTS())),
      el('p', {}, link('https://github.com/gcerretani/antenati/tree/master/docs', t('The complete guide, on the internet')), ' · ', link('https://github.com/gcerretani/antenati/issues', t('Report a problem')))));
    if (wanted) $(`[data-topic="${CSS.escape(wanted)}"]`, this.view)?.scrollIntoView({ block: 'nearest' });
  }
}

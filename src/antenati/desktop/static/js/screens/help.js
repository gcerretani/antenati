// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Short answers, without leaving the app. "#help/results" opens one of them.
import { $, el, fill } from '../dom.js';
import { t } from '../text.js';
import { plain } from '../grouping.js';
import { link } from '../widgets.js';
import { Screen } from '../screen.js';
import { SHORTCUTS, keyList } from '../shortcuts.js';

const TOPICS = () => ({
  find: [t('How do I find a register on the portal?'), [t('Open the Portale Antenati and search the registers by town, year and kind of act: births, marriages or deaths.'), t('Open a register from the list, until you see the images of its pages.'), t('Click on the address at the top of the browser, copy it with Ctrl+C and paste it in “Add a register”.')], () => el('div.address', { 'aria-hidden': 'true' }, el('span', {}, 'https://antenati.cultura.gov.it/ark:/12657/an_ua…'), el('kbd', {}, 'Ctrl'), el('kbd', {}, 'C'))],
  start: [t('How does it work?'), [t('Download a register from the Portale Antenati, or add a folder of photos.'), t('Write the surnames you look for. An artificial intelligence that reads old handwriting looks at every page.'), t('Look at the pages it points out and decide: the last word is always yours.')]],
  results: [t('What do the results mean?'), [t('Read twice: a second reading, made without being told your surnames, found it too. These are the surest.'), t('Similar readings: a surname one letter away. It may be a variant of the time, a misreading or another family.'), t('Seen only once: only the first look saw it. Check it by eye.')]],
  missed: [t('A surname was not found: is it really not there?'), [t('Not necessarily. Models miss names, above all in faded or crowded pages.'), t('Try another spelling, the surname of the husband or wife, or another service.')]],
  cost: [t('How much does it cost?'), [t('With Claude or Codex nothing more than your subscription: the search pauses by itself before using it up.'), t('With OpenRouter about 1.40 USD for 1000 pages, plus the pages read again. You choose the most to spend.'), t('Pages already read are not paid for again.')]],
  privacy: [t('Where do my images go?'), [t('Nowhere, until you press the button that says how many pages are sent and to whom.'), t('Results and judgements stay on this computer. With Ollama the images do too.')]],
  judge: [t('How do I judge the results, and change my mind?'), [t('“Review one at a time” shows each result beside its page and asks if it is who you look for. The keys 1, 2 and 3 answer.'), t('Ctrl+Z undoes the judgements one after the other. Pressing the same answer again removes it.')]],
  people: [t('A page names several people with my surname: what do I do?'), [t('Answer that who you look for is there. The app then asks which of them, and you can tick more than one.'), t('Godparents and witnesses count too: the role is written beside each name, when it was read.')]],
  page: [t('How do I look closely at a page?'), [t('Use the mouse wheel, the + and − buttons or a double click, and drag to move. 0 shows the whole page again.'), t('“Go to the name” brings you to the writing that was found.')]],
  several: [t('How do I search in several registers at once?'), [t('In “My registers” press “Choose several” and tick them, or “Search here” beside an archive or a place. They are read one after the other.'), t('“Surnames” then shows in which registers each surname was found.')]],
  save: [t('How do I save or print the results?'), [t('In a register open the “…” menu and choose “Save the results in a file”: it opens with Excel and similar programs.'), t('The images are ordinary files: “Open the folder”, in the same menu, shows them.')]],
  stop: [t('Can I stop a download or a search and continue later?'), [t('Yes, with “Stop”, or by closing the app. What was read is kept, and is not paid for again.'), t('Open the register again and press “Continue”.')]],
  remove: [t('How do I remove a register?'), [t('In its “…” menu choose “Take off the list”. The images stay in their folder, and the results come back if you add it again.')]],
  api: [t('What is the OpenRouter key?'), [t('A long code that lets the app use your OpenRouter account, where you load a few dollars. You create it on their site and paste it in “Who reads the pages”.'), t('Claude, Codex and Ollama need no key.')]],
  looks: [t('How do I change the language or the colours?'), [t('In “About”, at the bottom of the menu.')]],
  moved: [t('I moved a folder: did I lose the results?'), [t('No. Open the register and press “Find the folder”: results and judgements follow it.')]],
});

// Other words people may look for, in every language: nobody searches with ours.
const WORDS = {
  people: 'testimoni padrino madrina genitori famiglia omonimi atto witnesses parents family temoins parrain testigos padrinos', page: 'zoom ingrandire ingrandimento immagine leggere enlarge image picture agrandir imagen ampliar', several: 'archivio archivi piu registri tutti insieme gruppo coda archive queue many plusieurs registres archives varios archivo cola',
  api: 'chiave api key cle clave codice password account token', looks: 'lingua italiano inglese tema scuro chiaro language english dark light theme langue francais sombre clair idioma espanol oscuro claro',
  keys: 'tasti tastiera scorciatoie shortcuts keyboard touches raccourcis teclas atajos',
  find: 'link url copiare copier copiar scaricare download telecharger descargar', cost: 'prezzo soldi pagare price money pay prix payer precio pagar gratis abbonamento quota costo couts coste',
  privacy: 'sicurezza dati internet security data donnees seguridad datos', missed: 'errore sbaglio error erreur manca',
  judge: 'annullare ripristinare giudizio undo annuler deshacer sbagliato', save: 'esportare export exporter exportar file csv excel stampare imprimer imprimir',
  stop: 'fermare interrompere riprendere pausa arreter reprendre parar detener continuar resume', remove: 'eliminare cancellare togliere delete supprimer borrar eliminar', moved: 'spostare cartella persa perdu perdido',
};

export class HelpScreen extends Screen {
  get title() { return t('Guide'); }

  async open(wanted) {
    const search = el('input', { type: 'search', placeholder: t('Search in the guide'), 'aria-label': t('Search in the guide'), oninput: () => {
      const words = plain(search.value).split(/\s+/).filter(Boolean).map(w => w.length > 4 ? w.replace(/[aeiou]*s?$/, '') : w);  // "colore" also finds "colori"
      let first = true;
      for (const topic of this.view.querySelectorAll('[data-topic]')) {
        topic.hidden = !words.every(w => plain(`${topic.textContent} ${WORDS[topic.dataset.topic] ?? ''}`).includes(w));
        if (topic.tagName === 'DETAILS') topic.open = words.length > 0 && !topic.hidden && first;
        if (!topic.hidden) first = false;
      }
      none.hidden = !first;
    } }), none = el('p.soft', { hidden: true, role: 'status' }, t('Nothing in this guide. Try the complete one, below.'));
    fill(this.view, el('div.page', {}, el('h1', { tabindex: -1 }, t('Guide')), el('div', {}, search), none,
      el('div.questions', {}, Object.entries(TOPICS()).map(([key, [question, lines, picture]]) => el('details', { open: key === (wanted ?? 'start'), 'data-topic': key }, el('summary', {}, el('h2', {}, question)), el('ul', {}, lines.map(line => el('li', {}, line))), picture?.()))),
      el('section.stack', { 'data-topic': 'keys' }, el('h2', {}, t('Keys')), keyList(SHORTCUTS())),
      el('div.row.links', {}, link('https://gcerretani.github.io/antenati/', t('The complete guide, on the internet')), link('https://github.com/gcerretani/antenati/issues', t('Report a problem')))));
    if (wanted) $(`[data-topic="${CSS.escape(wanted)}"]`, this.view)?.scrollIntoView({ block: 'nearest' });
  }
}

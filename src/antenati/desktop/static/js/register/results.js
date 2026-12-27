// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The left side of a register: its title, the search, what was read, and the list of results.
import { el, fill, icon } from '../dom.js';
import { countPages, t, tn } from '../text.js';
import { complete, findFolder, goTo, pagesText, registerMenu } from '../registers.js';
import { SHORTCUTS, keyList } from '../shortcuts.js';
import { STATUSES, agentNote, chosenOf, many, markName, markOf, records, statusHint, statusTitle, whichOnes } from './findings.js';

/** `screen` is the RegisterScreen. */
export function drawResults(screen) {
  const { data, findings } = screen, any = findings.length > 0;
  fill(screen.side,
    el('div.title', {}, el('div.grow', {}, el('h1', { tabindex: -1 }, data.title), data.exists && el('p.soft', {}, pagesText(data))),
      registerMenu(data, { after: () => goTo('#registers'), hasResults: any })),
    !data.exists && missingFolder(data),
    data.exists && screen.search.node,
    data.exists && !screen.searching && coverage(screen),
    any && tools(screen),
    any && list(screen),
    any && el('div', {}, el('a.what', { href: '#help/results' }, t('What do the results mean?')), keys()));
}

function keys() {
  const mine = SHORTCUTS().slice(0, 7);  // the others are for the other screens
  return el('details', {}, el('summary', {}, t('Keys')), keyList(mine));
}

function missingFolder(data) {
  return el('div.note.bad.stack', {}, el('b', {}, t('The folder of this register was moved or deleted.')), el('p', {}, t('Results and marks are still here. If you moved the folder, show where it is now.')), el('small.wrap', {}, data.folder),
    el('div.row', {}, el('button.b', { type: 'button', onclick: () => findFolder(data) }, icon('folder'), t('Find the folder')), data.url && el('button.b', { type: 'button', onclick: () => complete(data) }, icon('download'), t('Download it again'))));
}

// Which pages were read for each surname. Without it, a register read only in part would look finished.
function coverage(screen) {
  const { results, pages, total } = screen.data, groups = new Map();
  for (const name of Object.keys(results.pages_read)) {
    const missing = results.pages_missing[name] ?? '';
    if (results.unfinished.some(r => r.surnames.includes(name))) continue;  // the search panel offers to continue it
    groups.set(missing, [...groups.get(missing) ?? [], name]);
  }
  const lines = [...groups].map(([missing, names]) => {
    const left = countPages(missing), seen = names.filter(n => !results.never_seen.includes(n)), never = names.filter(n => results.never_seen.includes(n));
    return el('div', {},
      el('p', {}, el('b', {}, names.join(', ')), ': ', left || total > pages ? tn(pages - left, '{count} page read of {pages}.', '{count} pages read of {pages}.', { pages: total }) : t('all pages read.'), ' ',
        never.length > 0 && (seen.length ? t('Never seen: {names}. They may have been missed.', { names: never.join(', ') }) : tn(never.length, 'It was not seen, but it may have been missed.', 'They were not seen, but they may have been missed.'))),
      left > 0 && el('button.b.plain', { type: 'button', onclick: () => screen.search.prefill({ surnames: names, pages: missing }) }, tn(left, 'Read the other page', 'Read the other {count} pages')));
  });
  const absent = total - pages;
  return lines.length > 0 && el('div.coverage', {}, lines, absent > 0 && el('div', {}, el('p', {}, tn(absent, '{count} page is not on this computer, so nobody has read it.', '{count} pages are not on this computer, so nobody has read them.')),
    screen.data.url && el('button.b.plain', { type: 'button', onclick: () => complete(screen.data) }, tn(absent, 'Download the missing page', 'Download the {count} missing pages'))));
}

function tools(screen) {
  const { filter, findings } = screen, fresh = findings.filter(f => !screen.known.has(f.id)).length, names = [...new Set(findings.map(f => f.surname))].sort(), left = findings.filter(f => !markOf(f)), later = findings.filter(f => markOf(f) === 'later');
  const change = changes => { 
    Object.assign(filter, changes);
    const shown = screen.shown();
    if (shown.length && !shown.some(f => f.id === screen.finding?.id)) screen.choose(shown[0], { byUser: false }); else screen.drawSide();  // the chosen result is one of those in the list
  };
  // With a filter, only what it shows: the others wait for their turn.
  const visible = new Set(screen.shown()), some = list => { const seen = list.filter(f => visible.has(f)); return seen.length ? screen.shown().filter(f => seen.includes(f)) : list; };
  const queue = some(left.length ? left : later);
  return el('div.stack', {},
    queue.length > 0 ? el('button.b.main.review-all', { type: 'button', onclick: () => screen.startReview(queue) }, left.length ? t('Review one at a time ({count})', { count: queue.length }) : t('Review those left open ({count})', { count: queue.length }))
      : el('p.note.good', {}, t('You have judged every result of this register.')),
    (names.length > 1 || findings.length > 3) && el('details.filters', { open: screen.filtering, ontoggle: e => { screen.filtering = e.target.open; } }, el('summary', {}, t('Filter and sort'), narrowed(filter) && el('span.tag', {}, narrowed(filter))), el('div.stack', {},
    (names.length > 1 || (fresh > 0 && fresh < findings.length)) && el('div.chips', { role: 'group', 'aria-label': t('Surnames') },
      fresh > 0 && fresh < findings.length && el('button', { type: 'button', 'data-key': 'fresh', 'aria-pressed': String(filter.fresh), onclick: () => change({ fresh: !filter.fresh, surname: null }) }, t('New ({count})', { count: fresh })),
      [null, ...names].map(name => el('button', { type: 'button', 'aria-pressed': String(!filter.fresh && filter.surname === name), 'data-key': `filter-${name}`, onclick: () => change({ surname: name, fresh: false }) }, name ?? t('All of them')))),
    findings.length > 3 && el('div.row', {}, el('label.check.grow', {}, el('input', { type: 'checkbox', checked: filter.todo, 'data-key': 'todo', onchange: e => change({ todo: e.target.checked }) }), t('Only those still to judge')),
      el('select', { 'aria-label': t('Order'), 'data-key': 'sort', onchange: e => change({ sort: e.target.value }) }, el('option', { value: 'status', selected: filter.sort === 'status' }, t('Surest first')), el('option', { value: 'page', selected: filter.sort === 'page' }, t('By page')))))));
}

// What the list is showing, when it is not everything: it must be seen with the filters closed too.
const narrowed = filter => [filter.fresh && t('New'), filter.surname, filter.todo && t('To judge')].filter(Boolean).join(', ');

function list(screen) {
  const shown = screen.shown();
  const first = shown.some(f => f.id === screen.finding?.id) ? screen.finding.id : shown[0]?.id;  // the one the Tab key reaches
  const items = findings => el('ul', {}, findings.map(f => item(screen, f, f.id === first)));
  if (!shown.length) return el('p.soft', {}, t('No result with these filters.'));
  if (screen.filter.sort === 'page') return el('div.results', {}, items(shown));
  return el('div.results', {}, STATUSES.map(status => {
    const findings = shown.filter(f => f.status === status);
    return findings.length > 0 && el('section', {}, el('h2', {}, `${statusTitle(status)} (${findings.length})`, el('span.hint', {}, statusHint(status))), items(findings));
  }));
}

function item(screen, f, reachable) {
  const chosen = f.id === screen.finding?.id, mark = markOf(f);
  return el('li', {}, el('button', { type: 'button', 'data-key': `result-${f.id}`, tabindex: reachable ? 0 : -1, class: mark === 'no' ? 'done-no' : '', 'aria-current': chosen ? 'true' : null, onclick: () => screen.choose(f) },
    mark === 'no' ? icon('remove') : icon(f.status), el('span', {}, records(f, { others: chosen, most: 3, rest: chosen }), chosen && agentNote(f, 'small'),
      mark && el(`span.tag.${mark}`, {}, mark === 'yes' && chosenOf(f).length ? chosenOf(f).map(p => p.name).join(', ') : markName(mark, f)), !screen.known.has(f.id) && el('span.tag.new', {}, t('New'))),
    el('small', {}, t('page {page}', f))),
    chosen && mark === 'yes' && many(f) && whichOnes(f, async people => { await screen.mark(f, 'yes', people); screen.drawSide(); }));
}

// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Building the page. `el` makes a widget, `fill` puts widgets inside another one, replacing what was there.
// Everything that comes from pages or models goes through textContent, never through HTML.

/** The first element that matches a CSS selector. */
export const $ = (selector, root = document) => root.querySelector(selector);

/**
 * Make an element: `el('button.b.main', { onclick: save }, 'Save')` is `<button class="b main">Save</button>`.
 * Attributes that start with "on" are event handlers. Children may be text, elements or lists; null and false are skipped.
 */
export function el(tag, attributes = {}, ...children) {
  const [name, ...classes] = tag.split('.');
  const node = document.createElement(name);
  if (classes.length) node.className = classes.join(' ');
  for (const [key, value] of Object.entries(attributes)) {
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key in node && typeof value !== 'string') node[key] = value;
    else if (value !== undefined && value !== null && value !== false) node.setAttribute(key, value === true ? '' : value);
  }
  fill(node, ...children);
  return node;
}

/** Replace the content of an element. The keyboard focus stays on the same thing, if it is still there. */
export function fill(node, ...children) {
  const active = document.activeElement, inside = active && active !== node && node.contains(active), key = inside && focusKey(active);
  node.replaceChildren(...children.flat(Infinity).filter(c => c !== null && c !== undefined && c !== false));
  if (!inside) return;
  const again = active.isConnected ? active : [...node.querySelectorAll(FOCUSABLE)].find(n => focusKey(n) === key && !n.disabled && n.getClientRects().length);  // not one that is folded away
  const title = $('#view h1');  // where everything else starts
  if (title) title.tabIndex = -1;
  const caret = again && again !== active && active.selectionStart;
  const known = again ?? $('[data-landing]', node);
  if (known) known.focus({ preventScroll: true }); else (title ?? $('#view')).focus();  // there it must be seen
  if (typeof caret === 'number') again.setSelectionRange(caret, caret);
}
const FOCUSABLE = 'a, button, input, select, summary, [tabindex]';
const focusKey = node => node.dataset.key ?? `${node.tagName} ${node.getAttribute('aria-label') ?? node.textContent}`;

// Drawn on a 24 x 24 grid.
const EYE = 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z', CIRCLE = 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z';
const ICONS = {
  registers: 'M4 5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2zM4 20a2 2 0 0 0 2 1h13v-3M9 7h6',
  add: 'M12 5v14M5 12h14',
  person: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 20c1-4 4-6 8-6s7 2 8 6',
  open: 'M9 6l6 6-6 6',
  reader: EYE,
  help: `${CIRCLE}M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .8-1 1.7M12 16.5v.01`,
  about: `${CIRCLE}M12 11v5M12 8v.01`,
  heart: 'M12 20s-7-4.6-9-9c-1.5-3.5.5-7 4-7 2.2 0 3.9 1.2 5 3 1.1-1.8 2.8-3 5-3 3.5 0 5.5 3.5 4 7-2 4.4-9 9-9 9z',
  confirmed: `${CIRCLE}M8 12.5l2.7 2.7L16 9.5`,
  similar: `${CIRCLE}M7.5 13c1.5-2.2 3-2.2 4.5-1s3 1.2 4.5-1`,
  to_check: EYE,
  whole: 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5',
  target: 'M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM12 2v4M12 18v4M2 12h4M18 12h4',
  marker: 'M4 20h16M7 15l9-10 4 3.5-9 9.5H7z',
  out: 'M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5',
  next: 'M9 5l7 7-7 7',
  back: 'M15 5l-7 7 7 7',
  plus: 'M12 6v12M6 12h12',
  minus: 'M6 12h12',
  folder: 'M3 6a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l5 5',
  download: 'M12 4v11M7 11l5 5 5-5M5 20h14',
  sheet: 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
  remove: 'M6 6l12 12M18 6L6 18',
  stop: 'M7 7h10v10H7z',
  done: 'M5 12.5l4.5 4.5L19 7.5',
};
export function icon(name, extra = '') {
  const make = (tag, attributes) => {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  };
  const svg = make('svg', { viewBox: '0 0 24 24', class: `i ${extra} i-${name}`, 'aria-hidden': 'true' });
  svg.append(make('path', { d: ICONS[name] }));
  return svg;
}

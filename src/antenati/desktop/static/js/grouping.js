// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The list of registers, organised as the portal does or by place. No drawing here: see screens/registers.js.
import { t } from './text.js';

const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });
export const compare = (a, b) => collator.compare(a, b);
export const plain = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

export const place = r => r.context.at(-1) ?? '';
export const archive = r => r.context[0] ?? '';
/** What tells a register from the others of the same place: "Morti 1814". */
export const kindAndYear = r => [r.kind, r.year].filter(Boolean).join(' ') || r.title;
const inOrder = registers => [...registers].sort((a, b) => compare(a.year ?? '', b.year ?? '') || compare(a.title, b.title));

function split(registers, nameOf) {
  const groups = new Map();
  for (const r of registers) { const name = nameOf(r); if (groups.has(name)) groups.get(name).push(r); else groups.set(name, [r]); }
  return [...groups].sort(([a], [b]) => compare(a, b));
}
const places = (registers, key) => split(registers, place).map(([name, all]) => ({ key: `${key}/${name}`, name, registers: inOrder(all), groups: null }));

/**
 * A tree of { key, name, registers, groups }: `registers` are all those inside, `groups` the parts, or null at the last level.
 * by 'archive': archive, collection, place, as on the portal. by 'place': only the place, whatever archive keeps its registers.
 */
export function group(registers, by) {
  const portal = registers.filter(r => r.context.length), own = registers.filter(r => !r.context.length);
  const tree = by === 'place' ? places(portal, 'place')
    : split(portal, archive).map(([name, all]) => ({ key: name, name, registers: all, groups:
      split(all, r => r.context.slice(1, -1).join(' › ')).flatMap(([collection, some]) => {
        const inside = places(some, `${name}/${collection}`);
        return collection ? { key: `${name}/${collection}`, name: collection, registers: some, groups: inside } : inside;  // some archives have no collections
      }) }));
  if (own.length) tree.push({ key: 'own', name: t('Folders from this computer'), registers: inOrder(own), groups: null });
  return tree;
}

/** "1808–1868", from what is written on the registers. */
export function years(registers) {
  const all = registers.flatMap(r => (r.year ?? '').match(/\b1\d{3}\b/g) ?? []).sort();
  return !all.length ? '' : all[0] === all.at(-1) ? all[0] : `${all[0]}–${all.at(-1)}`;
}

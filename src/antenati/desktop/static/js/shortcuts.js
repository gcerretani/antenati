// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The keys of the app, in one place: shown in the guide, in a register and by pressing "?".
import { el } from './dom.js';
import { t } from './text.js';
import { tell } from './widgets.js';

export const SHORTCUTS = () => [
  [['1', '2', '3'], t('Judge the chosen result')], [['↑', '↓'], t('Another result')], [['←', '→'], t('Another page')],
  [['Z'], t('Go to the name')], [['+', '−', '0'], t('Enlarge, reduce, whole page')], [['Ctrl', 'Z'], t('Undo the last judgement')], [['Esc'], t('Back to the list')], [['/'], t('Look for a register')], [['N'], t('Add a register')], [['?'], t('Show these keys')],
];
export const keyList = keys => el('dl.keys', {}, keys.map(([names, text]) => el('div', {}, el('dt', {}, names.map(n => el('kbd', {}, n))), el('dd', {}, text))));
export const showKeys = () => tell(t('Keys'), keyList(SHORTCUTS()));

// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// A screen fills the part of the window on the right of the menu, one at a time. The others extend this class.
import { $ } from './dom.js';

export class Screen {
  constructor() { this.view = $('#view'); }
  /** The name of the screen, in the title of the window. */
  get title() { return 'Antenati'; }
  /** Draw it. `argument` is what follows the slash in the address, such as the ID of a register. */
  async open(_argument) {}
  /** Something is running in the background: see onJob in state.js. */
  async jobChanged(_name, _job, _change, _ended) {}
  /** A key that no field has used. True if the screen did something with it. */
  keyPressed(_event) { return false; }
  /** Another screen is about to take its place. */
  close() {}
}

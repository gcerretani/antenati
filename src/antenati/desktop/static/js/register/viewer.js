// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The image of a page with the names found on it. It opens whole; the wheel, the buttons or a click on a name zoom in.
import { el, fill } from '../dom.js';
import { t } from '../text.js';

const MARGIN = 20, LARGEST = 6;

export class Viewer {
  constructor(stage, { onchoose }) {
    Object.assign(this, { stage, onchoose, x: 0, y: 0, scale: 1, whole: true, source: null, fingers: new Map(), width: 0, height: 0, places: [], next: 0 });
    this.image = el('img', { alt: '', draggable: false });
    this.marks = el('div.names');
    this.sheet = el('div.sheet', { hidden: true }, this.image, this.marks);
    this.message = el('div.message', { role: 'status' });
    stage.append(this.sheet, this.message);
    stage.addEventListener('keydown', e => this.key(e));
    const at = e => { const box = stage.getBoundingClientRect(); return [e.clientX - box.left, e.clientY - box.top]; };
    stage.addEventListener('wheel', e => { e.preventDefault(); this.zoom(Math.exp(-e.deltaY * (e.deltaMode ? .05 : .0015)), ...at(e), false); }, { passive: false });
    stage.addEventListener('pointerdown', e => { if (this.pinch(e, at)) return; if (e.button === 0) { stage.setPointerCapture(e.pointerId); this.drag = { x: e.clientX, y: e.clientY, from: [this.x, this.y], whole: this.whole, moved: false }; } });
    stage.addEventListener('pointermove', e => {
      if (this.pinch(e, at)) return;
      const d = this.drag;
      if (!d || (!d.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 4)) return;
      // A finger that goes up or down past a whole page is scrolling the window, where the window scrolls.
      if (!d.moved && e.pointerType === 'touch' && this.whole && getComputedStyle(stage).touchAction === 'pan-y' && Math.abs(e.clientY - d.y) >= Math.abs(e.clientX - d.x)) { this.drag = null; return; }
      d.moved = true; this.whole = false;
      this.move(d.from[0] + e.clientX - d.x, d.from[1] + e.clientY - d.y, this.scale, false);
    });
    stage.addEventListener('pointerup', e => {
      this.fingers.delete(e.pointerId);
      const clicked = this.drag && !this.drag.moved && document.elementsFromPoint(e.clientX, e.clientY).find(n => n.classList.contains('match'));
      this.drag = null;
      if (clicked) { this.pick(Number(clicked.dataset.index)); }
    });
    stage.addEventListener('pointercancel', () => { if (this.drag?.moved && this.drag.whole) this.fit(false); });  // the browser took the finger: as if nothing had happened
    for (const name of ['pointercancel', 'lostpointercapture']) stage.addEventListener(name, e => { this.fingers.delete(e.pointerId); this.drag = null; });
    stage.addEventListener('dblclick', e => this.zoom(2, ...at(e)));
    new ResizeObserver(() => { if (this.whole) this.fit(false); }).observe(stage);
  }

  // Two fingers enlarge and move the page, around the point between them. Answers whether there are two.
  pinch(event, at) {
    if (event.pointerType !== 'touch' || (event.type === 'pointermove' && !this.fingers.has(event.pointerId))) return false;
    const middle = () => { const [[a, b], [c, d]] = this.fingers.values(); return { x: (a + c) / 2, y: (b + d) / 2, wide: Math.hypot(a - c, b - d) || 1 }; };
    const before = this.fingers.size === 2 && this.fingers.has(event.pointerId) ? middle() : null;
    if (event.type === 'pointerdown') this.stage.setPointerCapture(event.pointerId);
    this.fingers.set(event.pointerId, at(event));
    if (this.fingers.size !== 2) return false;
    this.drag = null;
    if (before) {
      const now = middle();
      this.x += now.x - before.x; this.y += now.y - before.y;
      this.zoom(now.wide / before.wide, now.x, now.y, false);
    }
    return true;
  }

  pick(index) { const place = this.places[index]; this.onchoose(place.finding); this.look(place); }

  // The arrows move the page only when it is enlarged; otherwise they turn it, as everywhere else in the screen.
  key(event) {
    const step = 80, move = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] }[event.key];
    if (event.ctrlKey || event.altKey || event.metaKey) return;
    if (move && !this.whole) this.move(this.x + move[0], this.y + move[1], this.scale, true);
    else if (event.key === '+') this.zoom(1.4);
    else if (event.key === '-') this.zoom(1 / 1.4);
    else if (event.key === '0') this.fit();
    else return;
    event.preventDefault();
  }

  // `source` is the page at screen size, `original` the file itself, asked for only when zooming in.
  show(source, original, description) {
    if (!source) { this.source = null; this.empty(t('This image is no longer in the folder.')); return; }
    if (source === this.source) return;
    this.source = source; this.next = 0;
    // The page on screen stays until the next one is ready, so that nothing flashes.
    const loader = new Image();
    const late = setTimeout(() => { if (this.source === source) { this.sheet.hidden = true; this.message.hidden = false; this.message.textContent = t('Loading the page…'); } }, 400);
    loader.onload = () => {
      clearTimeout(late);
      if (this.source !== source) return;
      this.original = original; this.width = loader.naturalWidth; this.height = loader.naturalHeight;
      this.image.src = source; this.image.alt = description;
      this.sheet.style.width = `${this.width}px`; this.sheet.style.height = `${this.height}px`;
      this.sheet.hidden = false; this.message.hidden = true;
      this.draw(); this.fit(false);
    };
    loader.onerror = () => { clearTimeout(late); if (this.source === source) this.empty(t('This image cannot be opened.')); };
    loader.src = source;
  }
  empty(text) { this.sheet.hidden = true; this.message.hidden = false; this.message.textContent = text; }

  // places: [{ box: [left, top, right, bottom] from 0 to 1, finding, name, current }]
  names(places) { this.places = places; this.next = 0; if (!this.sheet.hidden) this.draw(); }
  draw() {
    fill(this.marks, this.places.map(({ box: [left, top, right, bottom], finding, name: text, current }, index) => {
      const px = (right - left) * .16, py = (bottom - top) * .18;  // the models may be off by a few letters
      const name = el('button', { type: 'button', class: current ? 'match current' : 'match', title: text, 'aria-label': text, 'data-index': String(index), 'data-key': `match-${finding.id}-${left}`, onclick: e => { if (e.detail === 0) this.pick(index); } });  // the mouse is handled by the stage
      Object.assign(name.style, { left: `${(left - px) * 100}%`, top: `${(top - py) * 100}%`, width: `${(right - left + 2 * px) * 100}%`, height: `${(bottom - top + 2 * py) * 100}%` });
      return name;
    }));
  }

  fit(glide = true) {
    const { clientWidth: w, clientHeight: h } = this.stage;
    if (!this.width || !w || !h) return;
    const scale = Math.min((w - 2 * MARGIN) / this.width, (h - 2 * MARGIN) / this.height);
    this.whole = true; this.next = 0;
    this.move((w - this.width * scale) / 2, (h - this.height * scale) / 2, scale, glide);
  }
  zoom(factor, x = this.stage.clientWidth / 2, y = this.stage.clientHeight / 2, glide = true) {
    const scale = Math.min(LARGEST, Math.max(.05, this.scale * factor)), k = scale / this.scale;
    this.whole = false;
    this.move(x - (x - this.x) * k, y - (y - this.y) * k, scale, glide);
  }
  // The names of the chosen result, one after the other.
  lookNext() {
    const mine = this.places.filter(p => p.current);
    if (mine.length) this.look(mine[this.next++ % mine.length]);
  }
  /** The user chose another result on a page that is enlarged: its name must not stay out of sight. */
  reveal() {
    const mine = this.places.filter(p => p.current), { clientWidth: w, clientHeight: h } = this.stage;
    const inSight = ({ box: [left, top, right, bottom] }) => this.x + left * this.width * this.scale > 0 && this.x + right * this.width * this.scale < w && this.y + top * this.height * this.scale > 0 && this.y + bottom * this.height * this.scale < h;
    if (!this.whole && mine.length && !mine.some(inSight)) this.lookNext();
  }
  look({ box: [left, top, right, bottom] }) {
    const { clientWidth: w, clientHeight: h } = this.stage;
    const scale = Math.min(2, (w * .24) / ((right - left) * this.width));
    this.whole = false;
    this.move(w / 2 - (left + right) / 2 * this.width * scale, h / 2 - (top + bottom) / 2 * this.height * scale, scale, true);
  }
  move(x, y, scale, glide) {
    const { clientWidth: w, clientHeight: h } = this.stage, edge = 80;  // never lost outside the window
    this.scale = scale;
    this.x = Math.min(w - edge, Math.max(edge - this.width * scale, x));
    this.y = Math.min(h - edge, Math.max(edge - this.height * scale, y));
    this.sheet.classList.toggle('glide', glide);
    this.stage.classList.toggle('whole', this.whole);
    this.sheet.style.setProperty('--thick', `${2 / scale}px`);
    this.sheet.style.transform = `translate(${this.x}px, ${this.y}px) scale(${scale})`;
    if (scale > 1.05 && this.original) {  // sharper than the screen version
      const { original, source } = this, sharp = new Image();
      this.original = null;
      sharp.onload = () => { if (this.source === source) this.image.src = original; };
      sharp.src = original;
    }
  }
}

// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// The image of a page: zoom with the wheel or the buttons, move by dragging.
export class Viewer {
  constructor(stage, { t, el, icon, onpage }) {
    Object.assign(this, { stage, t, scale: 1, x: 0, y: 0, fitted: true, source: null });
    const button = (name, label, onclick) => el('button.b.icon', { title: label, 'aria-label': label, onclick }, icon(name));
    this.image = el('img', { alt: '', draggable: false });
    this.message = el('div.message', { role: 'status' });
    this.previous = button('back', t('Previous page'), () => onpage(-1));
    this.next = button('next', t('Next page'), () => onpage(1));
    this.place = document.createElement('span');
    stage.append(this.image, this.message, el('div.tools', { onpointerdown: e => e.stopPropagation() }, this.previous, this.place, this.next, el('i'),
      button('minus', t('Zoom out'), () => this.zoom(1 / 1.3)), el('button.b', { onclick: () => this.fit() }, t('Fit')), button('plus', t('Zoom in'), () => this.zoom(1.3))));
    this.image.addEventListener('load', () => { this.image.hidden = false; this.message.hidden = true; this.fit(); });
    this.image.addEventListener('error', () => this.empty(t('This image cannot be opened.')));
    stage.addEventListener('wheel', e => { e.preventDefault(); const box = stage.getBoundingClientRect(); this.zoom(Math.exp(-e.deltaY * (e.deltaMode ? .05 : .0015)), e.clientX - box.left, e.clientY - box.top); }, { passive: false });
    stage.addEventListener('pointerdown', e => { if (e.button === 0) { stage.setPointerCapture(e.pointerId); this.from = [e.clientX - this.x, e.clientY - this.y]; } });
    stage.addEventListener('pointermove', e => { if (this.from) { this.x = e.clientX - this.from[0]; this.y = e.clientY - this.from[1]; this.fitted = false; this.draw(); } });
    for (const end of ['pointerup', 'pointercancel']) stage.addEventListener(end, () => { this.from = null; });
    stage.addEventListener('dblclick', e => { if (!e.target.closest('.tools')) { const box = stage.getBoundingClientRect(); this.zoom(2, e.clientX - box.left, e.clientY - box.top); } });
    new ResizeObserver(() => { if (this.fitted) this.fit(); }).observe(stage);
  }
  show(source, place, description, previous, next) {
    this.place.textContent = place; this.previous.disabled = !previous; this.next.disabled = !next;
    if (!source) { this.source = null; this.empty(this.t('This image is no longer in the folder.')); return; }
    if (source === this.source) return;
    this.source = source; this.image.alt = description; this.image.hidden = true;
    this.message.hidden = false; this.message.textContent = this.t('Loading the page…');
    this.image.src = source;
  }
  empty(text) { this.image.hidden = true; this.message.hidden = false; this.message.textContent = text; }
  fit() {  // the whole width: handwriting is too small when the whole page is shown
    const { clientWidth: w } = this.stage, iw = this.image.naturalWidth;
    if (!iw || !w) return;
    this.scale = Math.min((w - 32) / iw, 1.2); this.x = (w - iw * this.scale) / 2; this.y = 16; this.fitted = true; this.draw();
  }
  zoom(factor, x = this.stage.clientWidth / 2, y = this.stage.clientHeight / 2) {
    const scale = Math.min(6, Math.max(.08, this.scale * factor)), k = scale / this.scale;
    this.x = x - (x - this.x) * k; this.y = y - (y - this.y) * k; this.scale = scale; this.fitted = false; this.draw();
  }
  draw() {
    const w = this.image.naturalWidth * this.scale, h = this.image.naturalHeight * this.scale, edge = 80;  // never lost outside the window
    this.x = Math.min(this.stage.clientWidth - edge, Math.max(edge - w, this.x)); this.y = Math.min(this.stage.clientHeight - edge, Math.max(edge - h, this.y));
    this.image.style.transform = `translate(${this.x}px, ${this.y}px) scale(${this.scale})`;
  }
}

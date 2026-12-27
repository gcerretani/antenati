// SPDX-FileCopyrightText: 2018 Giovanni Cerretani
// SPDX-License-Identifier: GPL-3.0-or-later
// Light or dark. <html data-theme> is what the user chose, <html data-shown> what css/theme.css follows.
// It is not a module, so that it runs before the first drawing and a dark window never flashes white.
(() => {
  const root = document.documentElement, dark = matchMedia('(prefers-color-scheme: dark)');
  const show = () => { root.dataset.shown = root.dataset.theme === 'auto' ? (dark.matches ? 'dark' : 'light') : root.dataset.theme; };
  dark.addEventListener('change', show);
  new MutationObserver(show).observe(root, { attributeFilter: ['data-theme'] });
  show();
})();

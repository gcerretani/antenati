# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Make the icons of each system from antenati.svg. Run it by hand after changing the drawing: pip install playwright pillow."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent


def main() -> None:
    drawing = (HERE / 'antenati.svg').read_text(encoding='utf-8')
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge')
        page = browser.new_page(viewport={'width': 1024, 'height': 1024})
        page.set_content(f'<style>body{{margin:0}}svg{{display:block;width:1024px}}</style>{drawing}')
        image = Image.open(io.BytesIO(page.screenshot(omit_background=True)))
        browser.close()
    image.resize((256, 256), Image.Resampling.LANCZOS).save(HERE / 'antenati.png', optimize=True)
    image.save(HERE / 'antenati.ico', sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
    image.save(HERE / 'antenati.icns')


if __name__ == '__main__':
    main()

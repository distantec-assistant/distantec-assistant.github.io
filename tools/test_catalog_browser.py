"""Small deterministic browser coverage for the catalog and its public games.

Install Playwright + Chromium, then run: python tools/test_catalog_browser.py.
Use --root _site to exercise the actual Pages bundle, and optionally pass a
separate Red Car checkout with --red-car ../red-car for combined local smoke.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
from threading import Thread
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


class CatalogHTTP(SimpleHTTPRequestHandler):
    def __init__(self, *args, root, red_car, **kwargs):
        self.red_car = red_car
        super().__init__(*args, directory=root, **kwargs)

    def translate_path(self, path):
        if self.red_car and urlsplit(path).path.startswith('/red-car/'):
            # Reuse the standard handler's normalization and traversal guards.
            check = super().translate_path(path)
            suffix = Path(check).relative_to(self.directory).parts
            if suffix and suffix[0] == 'red-car':
                return str(self.red_car.joinpath(*suffix[1:]))
        return super().translate_path(path)

    def log_message(self, *_):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):
            # Navigating away can cancel an audio download in normal use.
            pass


# Destination selectors are stable DOM from the games, not text or timings.
START = {
    '/bukvograd/': ('#play', '[data-st]'),
    '/bukvograd-2/': ('#start-listen', '#hear'),
    '/maze/': ('#play', '#canvas'),
    '/maze-2/': ('#continue', '[data-to="fork"]'),
    '/pary/': ('#tiles [data-t]', '#board button.mc[data-n]'),
    '/tsifrograd/': ('#play10', '[data-st]'),
    '/tsifrograd-2/': ('#start-journey', '[data-action="add"]'),
    '/uzory/': ('[data-i="0"]', 'button.op[data-k]'),
    '/uzory-2/': ('#start-lesson', 'button[data-act="paint"]'),
}
SPECIAL = {'/nes/blob-man/', '/novogodnee-priklyuchenie/', '/pary-2/', '/raskraska/'}
LAB = '/tsifrograd-lab/'


class CatalogSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(
            ('127.0.0.1', 0), partial(CatalogHTTP, root=cls.root, red_car=cls.red_car))
        cls.addClassCleanup(server.server_close)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        cls.addClassCleanup(worker.join)
        cls.addClassCleanup(server.shutdown)
        cls.origin = f'http://127.0.0.1:{server.server_port}'
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        chrome = os.environ.get('LAB_CHROME')
        cls.browser = cls.playwright.chromium.launch(executable_path=chrome)
        cls.addClassCleanup(cls.browser.close)

    def exercise(self, path, touch=False):
        context = self.browser.new_context(
            viewport={'width': 390 if touch else 1280, 'height': 850 if touch else 900},
            has_touch=touch, is_mobile=touch, reduced_motion='reduce', service_workers='block')
        errors = []

        def intercept(route):
            url = route.request.url
            if url.startswith(f'{self.origin}/'):
                route.continue_()
            else:
                errors.append(f'unexpected external resource: {url}')
                route.abort()

        try:
            context.route(re.compile(r'^https?://'), intercept)
            page = context.new_page()
            page.set_default_timeout(4000)
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('console', lambda message: errors.append(message.text)
                    if message.type == 'error' and re.search(
                        r'content[- ]security[- ]policy', message.text, re.I) else None)
            page.add_init_script('''
                window.__catalogCspViolations = [];
                document.addEventListener('securitypolicyviolation', event => {
                  window.__catalogCspViolations.push(
                    [event.effectiveDirective, event.blockedURI].join(': '));
                });
            ''')
            page.on('response', lambda response: errors.append(
                f'HTTP {response.status}: {response.url}') if response.status >= 400 else None)

            def activate(selector, index=0):
                control = page.locator(selector).nth(index)
                control.tap() if touch else control.click()

            response = page.goto(self.origin + path, wait_until='load')
            self.assertEqual(response.status, 200)
            viewport = page.locator('meta[name="viewport"]').get_attribute('content') or ''
            self.assertNotRegex(viewport, r'(?i)user-scalable\s*=\s*(?:no|0)\b')
            max_scale = re.search(r'(?i)maximum-scale\s*=\s*([0-9.]+)', viewport)
            if max_scale:
                self.assertGreaterEqual(float(max_scale.group(1)), 2)
            if path in START:
                selector, after = START[path]
                activate(selector)
                expect(page.locator(after).first).to_be_visible(timeout=5000)
                if path in ('/bukvograd/', '/tsifrograd/'):
                    activate('[data-st="0"]')
                    expect(page.locator('#repeat')).to_be_visible()
                elif path == '/maze-2/':
                    activate('[data-to="fork"]')
                    expect(page.locator('[data-to="hill"]')).to_be_visible()
                elif path == '/pary/':
                    card = page.locator('#board button[data-n="0"]')
                    expect(card).not_to_have_class(re.compile(r'\bdeal\b'), timeout=8000)
                    activate('#board button[data-n="0"]')
                    expect(card).to_have_class(re.compile(r'\bup\b'))
                    activate('#station [data-go="home"]')
                    expect(page.locator('#tiles [data-t]').first).to_be_visible()
                elif path == '/tsifrograd-2/':
                    activate('[data-action="add"][data-value="1"]')
                    expect(page.locator('[data-kind="load"][data-current="1"]')).to_be_visible()
            elif path == LAB:
                activate('#start-journey')
                expect(page.locator('[data-action="add"]').first).to_be_visible()
            elif path == '/':
                cards = page.locator('a.card').evaluate_all('(links) => links.map(a => a.pathname)')
                self.assertCountEqual(
                    cards, (set(START) | SPECIAL | {'/red-car/'}) - {'/nes/blob-man/'},
                    'Each public catalog card needs a corresponding smoke scenario')
                expect(page.locator('nav a[href="/nes/"]')).to_be_visible()
            elif path == '/nes/':
                activate('a.cart[href="./blob-man/"]')
                expect(page.locator('#action')).to_be_visible()
            elif path == '/nes/blob-man/':
                activate('#action')
                expect(page.locator('#action')).to_have_text('Пауза')
                activate('#action')
                expect(page.locator('#action')).to_have_text('Продолжить')
            elif path == '/novogodnee-priklyuchenie/':
                for scene in ('tree', 'shop', 'sky'):
                    activate(f'[data-go="{scene}"]')
                    expect(page.locator('#home')).to_be_visible()
                    expect(page.locator('h1')).not_to_have_text('Новогоднее приключение')
                    activate('#home')
                    expect(page.locator('h1')).to_have_text('Новогоднее приключение')
            elif path == '/pary-2/':
                page.goto(self.origin + path + '#open')
                buttons = page.locator('#board button[data-hero]')
                expect(buttons).to_have_count(4)
                hero = buttons.first.get_attribute('data-hero')
                activate(f'#board button[data-hero="{hero}"]')
                activate(f'#board button[data-hero="{hero}"]', 1)
                other = page.locator(f'#board button[data-hero]:not([data-hero="{hero}"])')
                next_hero = other.first.get_attribute('data-hero')
                activate(f'#board button[data-hero="{next_hero}"]')
                activate(f'#board button[data-hero="{next_hero}"]', 1)
                expect(page.locator('#feedback')).to_have_attribute('data-success', 'true')
                expect(page.locator('[data-award="open"]')).to_have_attribute('data-earned', 'true')
                page.reload()
                expect(page.locator('[data-award="open"]')).to_have_attribute('data-earned', 'true')
            elif path == '/raskraska/':
                activate('#paints [data-color]')
                area = page.locator('#board [data-area]').first
                before = area.get_attribute('aria-label')
                # The game deliberately exposes a keyboard action for SVG areas.
                area.press('Enter')
                expect(area).not_to_have_attribute('aria-label', before)
                saved = area.get_attribute('aria-label')
                page.reload()
                expect(area).to_have_attribute('aria-label', saved)
            elif path == '/red-car/':
                activate('#pickerBtn')
                expect(page.locator('#levelsModal')).to_be_visible()
            else:
                self.fail(f'Unknown route {path}')
            self.assertEqual(errors + page.evaluate('window.__catalogCspViolations'), [])
        finally:
            context.close()

    def test_mobile_zoom(self):
        paths = ['/maze/', '/bukvograd/', '/tsifrograd/', '/pary/', '/uzory/']
        if self.red_car or (self.root / 'red-car/index.html').is_file():
            paths.append('/red-car/')
        for path in paths:
            with self.subTest(path=path):
                context = self.browser.new_context(
                    viewport={'width': 390, 'height': 844},
                    has_touch=True, is_mobile=True, device_scale_factor=2)
                try:
                    page = context.new_page()
                    response = page.goto(self.origin + path, wait_until='load')
                    self.assertEqual(response.status, 200)
                    cdp = context.new_cdp_session(page)

                    def touch(kind, distance):
                        # Start in the heading, outside a canvas/drag surface.
                        points = [] if kind == 'touchEnd' else [
                            {'id': index, 'x': 175 + sign * distance, 'y': 32}
                            for index, sign in enumerate((-1, 1))
                        ]
                        cdp.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': points})

                    touch('touchStart', 12)
                    for distance in range(19, 81, 5):
                        touch('touchMove', distance)
                    touch('touchEnd', 0)
                    page.wait_for_function('visualViewport.scale > 1.1', timeout=4000)
                finally:
                    context.close()

    def test_public_games_desktop_and_touch(self):
        routes = ['/', '/nes/', *sorted(set(START) | SPECIAL)]
        if (self.root / 'tsifrograd-lab/index.html').is_file():
            routes.append(LAB)
        if self.red_car or (self.root / 'red-car/index.html').is_file():
            routes.append('/red-car/')
        else:
            print('Red Car is a separate build; its catalog link is checked here.')
        for touch in (False, True):
            for path in routes:
                with self.subTest(path=path, touch=touch):
                    self.exercise(path, touch=touch)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--red-car', type=Path, help='optional separate Red Car checkout')
    args = parser.parse_args()
    CatalogSmoke.root = args.root.resolve()
    CatalogSmoke.red_car = args.red_car.resolve() if args.red_car else None
    if not (CatalogSmoke.root / 'index.html').is_file():
        parser.error('--root must contain index.html')
    if CatalogSmoke.red_car and not (CatalogSmoke.red_car / 'index.html').is_file():
        parser.error('--red-car must contain index.html')
    unittest.main(argv=[__file__], verbosity=2)

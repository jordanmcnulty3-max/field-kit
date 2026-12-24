"""iPhone Home Screen app and a phone held sideways (v7.15): updates that skip the browser's own copy, files given through the
share sheet, press and hold on the map, the import picker, one Turn on compass button, the heading sideways on older Safari,
a wake lock that only pretends to hold, and nothing under the notch.

No iPhone runs here. It is stood in for by its user agent, navigator.standalone and, for the notch, the browser's own
safe-area override. What only a real iPhone can show is on the phone check in docs/iphone-first-test.md."""
import functools
import http.server
import json
import os
import re
import shutil
import threading

import pytest
from playwright.sync_api import expect

from .conftest import ENGINE
from .tac import store, open_map, center

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOW = 1_800_000_000_000
AT = [{'id': 'a', 'name': 'Camp', 'lat': 43.0, 'lon': -76.0, 't': NOW, 'kind': 'point'}]


def iphone(page, version='18_7', home=True):
    ua = f'Mozilla/5.0 (iPhone; CPU iPhone OS {version} like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148'
    page.add_init_script(f"""(() => {{
      Object.defineProperty(navigator, 'userAgent', {{ configurable: true, get: () => {json.dumps(ua)} }});
      Object.defineProperty(navigator, 'standalone', {{ configurable: true, get: () => {json.dumps(home)} }});
    }})()""")


def share_stub(page, error=None, can=True):
    page.add_init_script(f"""(() => {{
      window.__shared = [];
      const err = {json.dumps(error)};
      navigator.canShare = d => {json.dumps(can)} && !!(d && d.files && d.files.length);
      navigator.share = async d => {{
        const f = d.files[0];
        __shared.push({{ name: f.name, type: f.type, text: await f.text() }});
        if (err) throw new DOMException('x', err);
      }};
      window.__links = 0;
      const click = HTMLAnchorElement.prototype.click;
      HTMLAnchorElement.prototype.click = function () {{ if (this.download) __links++; else click.call(this); }};
    }})()""")


def shared(page):
    page.wait_for_function('__shared.length > 0')
    return page.evaluate('__shared')


# ---------- Updates ----------

class _CachingHandler(http.server.SimpleHTTPRequestHandler):
    """Like GitHub Pages: every file may be kept by the browser for 10 minutes."""
    def end_headers(self):
        self.send_header('Cache-Control', 'max-age=600')
        super().end_headers()

    def log_message(self, *a):
        pass


@pytest.fixture
def site(app_url, tmp_path):
    """A copy of the built app that a test can release a new version of, with service workers allowed."""
    import urllib.request
    for f in ('index.html', 'sw.js', 'manifest.json', 'leaflet.js', 'leaflet.css'):
        with urllib.request.urlopen(app_url.replace('index.html', f)) as r:
            (tmp_path / f).write_bytes(r.read())
    for f in ('icon-192.png', 'icon-512.png', 'icon-maskable-512.png'):
        shutil.copy(os.path.join(ROOT, f), tmp_path / f)
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(_CachingHandler, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield tmp_path, f'http://127.0.0.1:{server.server_address[1]}/'
    server.shutdown()
    server.server_close()


def release(folder, version):
    for f, pat, new in (('index.html', r"APP_VERSION = '[\d.]+'", f"APP_VERSION = '{version}'"),
                        ('sw.js', r"VERSION = 'fieldkit-v[\d.]+'", f"VERSION = 'fieldkit-v{version}'")):
        text, n = re.subn(pat, new, (folder / f).read_text(encoding='utf-8'))
        assert n == 1, f
        (folder / f).write_text(text, encoding='utf-8')


STORED = """async name => { const c = await caches.open(name), r = await c.match('./index.html');
  return r ? /APP_VERSION = '([\\d.]+)'/.exec(await r.text())[1] : null; }"""


@pytest.mark.skipif(ENGINE != 'chromium', reason='needs service workers under test control')
def test_a_new_version_is_stored_and_shown_at_once_not_the_browsers_old_copy(browser, site):
    folder, url = site
    release(folder, '90.1')
    ctx = browser.new_context(viewport={'width': 360, 'height': 640}, service_workers='allow')
    try:
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_function('navigator.serviceWorker.controller')
        page.goto(url + 'index.html')                      # the browser now holds its own copy of both addresses
        release(folder, '90.2')
        page.evaluate('navigator.serviceWorker.getRegistration().then(r => r.update())')
        page.evaluate("""async () => {   // the new version is in charge once it has removed the old one's store
          for (let i = 0; i < 200; i++) {
            const k = await caches.keys();
            if (k.includes('fieldkit-v90.2') && !k.includes('fieldkit-v90.1')) return;
            await new Promise(r => setTimeout(r, 50));
          }
          throw new Error('the new version never took over'); }""")
        assert page.evaluate(STORED, 'fieldkit-v90.2') == '90.2'
        page.goto('about:blank')
        page.goto(url)
        page.click('#menuBtn')
        expect(page.locator('#diag')).to_contain_text('Version 90.2')
    finally:
        ctx.close()


@pytest.mark.skipif(ENGINE != 'chromium', reason='the page context has no service worker API in this engine')
def test_waking_the_app_looks_for_an_update_at_most_once_an_hour(page, app_url):
    page.clock.install(time=NOW / 1000)
    page.goto(app_url)
    page.evaluate("""() => { window.__looks = 0;
      navigator.serviceWorker.getRegistration = async () => ({ update: async () => { __looks++; } }); }""")
    wake = "async () => { document.dispatchEvent(new Event('visibilitychange')); await 0; await 0; return __looks; }"
    assert page.evaluate(wake) == 0                        # just opened: the browser has already looked
    page.clock.set_system_time((NOW + 3_700_000) / 1000)
    assert page.evaluate(wake) == 1
    assert page.evaluate(wake) == 1


# ---------- Files ----------

def backup(page, app_url):
    store(page, wps=AT)
    page.goto(app_url)
    page.click('#menuBtn')
    page.click('#bkSave')


def test_home_screen_backup_uses_the_share_sheet_never_a_download_link(page, app_url):
    iphone(page)
    share_stub(page)
    backup(page, app_url)
    f = shared(page)[0]
    assert re.fullmatch(r'fieldkit-backup-\d{4}-\d\d-\d\d\.json', f['name']) and f['type'] == 'application/json'
    assert json.loads(json.loads(f['text'])['data']['fk.wps'])[0]['name'] == 'Camp'
    expect(page.locator('#bkMsg')).to_contain_text('Backed up')
    assert 'Downloads' not in page.inner_text('#bkMsg')
    assert page.evaluate('__links') == 0


@pytest.mark.parametrize('error,says', [('AbortError', 'Not backed up.'),
                                        ('NotAllowedError', 'Not backed up: the share sheet didn’t open. Try again.')])
def test_a_backup_not_shared_never_says_it_was_saved(page, app_url, error, says):
    iphone(page)
    share_stub(page, error)
    backup(page, app_url)
    expect(page.locator('#bkMsg')).to_have_text(says)
    assert page.evaluate('__links') == 0


def test_in_the_safari_tab_a_backup_is_still_a_download(page, app_url):
    iphone(page, home=False)
    share_stub(page)
    backup(page, app_url)
    expect(page.locator('#bkMsg')).to_contain_text('to Downloads')
    assert page.evaluate('[__links, __shared.length]') == [1, 0]


@pytest.mark.parametrize('error', [None, 'AbortError', 'NotAllowedError'])
def test_home_screen_export_uses_the_share_sheet(page, app_url, error):
    iphone(page)
    share_stub(page, error)
    store(page, wps=AT)
    open_map(page, app_url)
    page.evaluate('FK.io.openExport()')
    page.click('#exSave')
    f = shared(page)[0]
    assert f['name'].endswith('.gpx') and '<wpt ' in f['text']
    assert page.evaluate('__links') == 0
    if error is None:
        expect(page.locator('#toast')).to_have_text('Exported.')
        page.wait_for_function("!document.querySelector('#dlgExport').open")
    else:
        if error == 'NotAllowedError':
            expect(page.locator('#toast')).to_have_text('Not exported: the share sheet didn’t open. Try again.')
        assert page.evaluate("document.querySelector('#dlgExport').open") is True


def test_the_import_picker_greys_nothing_out_on_iphone(page, app_url):
    iphone(page)
    page.goto(app_url)
    assert page.evaluate("document.querySelector('#ioFile').accept") == ''


def test_the_import_picker_still_lists_map_files_elsewhere(page, app_url):
    page.goto(app_url)
    assert '.gpx' in page.evaluate("document.querySelector('#ioFile').accept")


# ---------- Map ----------

def test_press_and_hold_is_on_in_a_home_screen_app(page, app_url):
    iphone(page)
    open_map(page, app_url)
    assert page.evaluate('!!FK.leafletMap().tapHold && FK.leafletMap().tapHold.enabled()') is True


def test_press_and_hold_opens_the_marker_sheet(page, app_url):
    """Leaflet's own hold timer, driven by touch events: no browser contextmenu is involved."""
    iphone(page)
    open_map(page, app_url)
    page.evaluate("""() => { const m = document.querySelector('#map'), r = m.getBoundingClientRect(), e = new Event('touchstart', { bubbles: true, cancelable: true });
      const x = r.left + r.width / 2, y = r.top + r.height / 3;
      e.touches = [{ identifier: 1, target: m, clientX: x, clientY: y, pageX: x, pageY: y, screenX: x, screenY: y }];
      m.dispatchEvent(e); }""")
    expect(page.locator('#dlgMarker')).to_be_visible()


# ---------- Compass ----------

ASK = """(() => {
  for (const o of [window, Window.prototype]) {
    const d = Object.getOwnPropertyDescriptor(o, 'ondeviceorientationabsolute');
    if (d && d.configurable) delete o.ondeviceorientationabsolute;
  }
  DeviceOrientationEvent.requestPermission = () => new Promise(() => {});
})()"""


def test_one_turn_on_compass_button_at_a_time(page, app_url):
    page.clock.install(time=NOW / 1000)
    iphone(page)
    page.add_init_script(ASK)
    store(page, declMode='manual', wps=AT)
    page.goto(app_url + '#/tactical/position')
    page.wait_for_function("window.FK && FK.view() === 'position'")
    page.clock.run_for(900)
    expect(page.locator('#compassAsk')).to_be_visible()
    page.evaluate("FK._test.fix({ lat: 43.01, lon: -76.0, t: Date.now() }); FK.tac.setTarget({ type: 'marker', id: 'a' })")
    expect(page.locator('#nvCompassAsk')).to_be_visible()
    expect(page.locator('#compassAsk')).to_be_hidden()
    page.evaluate('FK.tac.setTarget(null)')
    expect(page.locator('#compassAsk')).to_be_visible()


@pytest.mark.parametrize('angle,want', [(0, '10°'), (90, '100°'), (-90, '280°')])
def test_heading_held_sideways_without_screen_orientation(page, app_url, angle, want):
    """Safari before 16.4 has only window.orientation: 90 is the phone turned to the left, -90 to the right."""
    iphone(page, '15_8')
    page.add_init_script(f"""Object.defineProperty(screen, 'orientation', {{ configurable: true, value: undefined }});
      Object.defineProperty(window, 'orientation', {{ configurable: true, value: {angle} }});""")
    store(page, declMode='manual')
    page.goto(app_url + '#/tactical/position')
    page.wait_for_function("window.FK && FK.view() === 'position'")
    page.evaluate('FK._test.heading(10)')
    expect(page.locator('#hdg')).to_have_text(want)


# ---------- Keep the screen on ----------

WAKE = """window.__asked = 0; Object.defineProperty(navigator, 'wakeLock', { configurable: true, value: {
  request: async () => { __asked++; return { addEventListener() {}, release: async () => {} }; } } });"""


@pytest.mark.parametrize('version,home,works', [
    ('17_5', True, False), ('18_3', True, False), ('18_4', True, True), ('18_7', True, True), ('26_1', True, True), ('17_5', False, True)])
def test_the_screen_is_never_said_to_stay_on_when_it_will_not(page, app_url, version, home, works):
    iphone(page, version, home)
    page.add_init_script(WAKE)
    page.goto(app_url + '#/tactical/position')
    page.wait_for_function("window.FK && FK.view() === 'position'")
    page.click('#wakeBtn')
    if works:
        expect(page.locator('#wakeBtn')).to_have_text('Screen stays on')
    else:
        expect(page.locator('#toast')).to_have_text('Can’t keep the screen on. Use Settings, Display & Brightness, Auto-Lock instead.')
        expect(page.locator('#wakeBtn')).to_have_text('Keep screen on')
    page.goto(app_url + '#/emergency/tool/cpr')
    page.click('#cprBtn')
    (expect(page.locator('#cprWake')).to_be_hidden if works else expect(page.locator('#cprWake')).to_be_visible)()


# ---------- Held sideways ----------

NOTCH = 59
OUTSIDE = """n => [...document.querySelectorAll('button,a,input,select,textarea,h1,h2')].filter(e => {
  const r = e.getBoundingClientRect();
  return r.width > 1 && r.height > 1 && e.checkVisibility() && (r.left < n || r.right > innerWidth - n);
}).map(e => e.id || e.textContent.trim().slice(0, 30))"""


def sideways(page, w=844, h=390):
    page.set_viewport_size({'width': w, 'height': h})
    page.context.new_cdp_session(page).send('Emulation.setSafeAreaInsetsOverride',
                                            {'insets': {'left': NOTCH, 'right': NOTCH, 'top': 0, 'bottom': 21}})


@pytest.mark.skipif(ENGINE != 'chromium', reason='the safe-area override is a Chromium test feature')
@pytest.mark.parametrize('path', ['tactical/position', 'tactical/ballistics', 'survival', 'emergency', 'emergency/tool/cpr',
                                  'emergency/cpr-adult', 'search'])
def test_nothing_to_tap_or_read_is_under_the_notch(page, app_url, path):
    sideways(page)
    store(page, advAck=True)
    page.goto(app_url + ('#/survival' if path == 'search' else '#/' + path))
    page.wait_for_function('window.FK && FK.route')
    if path == 'search':
        page.evaluate("FK.route.go('/search')")
    expect(page.locator({'emergency/tool/cpr': '#toolPane', 'emergency/cpr-adult': '#player', 'search': '#searchPane'}.get(path, '.tabbar'))).to_be_visible()
    assert page.evaluate(OUTSIDE, NOTCH) == []


@pytest.mark.skipif(ENGINE != 'chromium', reason='the safe-area override is a Chromium test feature')
@pytest.mark.parametrize('w,h', [(844, 390), (812, 375), (667, 375), (568, 320)])
def test_the_map_and_all_its_buttons_fit_a_phone_held_sideways(page, app_url, w, h):
    sideways(page, w, h)
    open_map(page, app_url)
    if h < 375:                                            # a 4-inch phone has no room for the "map isn't loading" note as well
        page.evaluate("document.querySelector('#mapNote').style.display = 'none'")
    got = page.evaluate("""() => {
      const box = e => e.getBoundingClientRect(), map = box(document.querySelector('#mapWrap')), tabs = box(document.querySelector('.tabbar'));
      const all = [...document.querySelectorAll('#mapWrap .mapctl button, #mMark, #mapWrap .leaflet-control-zoom a')].filter(e => e.checkVisibility());
      const bad = all.filter(e => { const r = box(e);
        const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return r.top < map.top || r.bottom > Math.min(map.bottom, tabs.top) + 0.5 || r.left < map.left || r.right > map.right || !(hit && e.contains(hit)); });
      return { n: all.length, bad: bad.map(e => e.id || e.title), under: map.bottom - tabs.top };
    }""")
    assert got['n'] >= 7 and got['bad'] == [] and got['under'] <= 0.5, got


def test_an_upright_phone_with_its_keyboard_up_keeps_the_ordinary_bars(page, app_url):
    page.set_viewport_size({'width': 412, 'height': 380})      # wider than tall, but not a phone on its side
    page.goto(app_url)
    assert page.evaluate("document.querySelector('.tabbar button').offsetHeight") >= 64

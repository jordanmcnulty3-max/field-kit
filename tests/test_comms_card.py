"""The comms card (#/survival/tool/commscard, key u:commscard): one card per phone with the ways the group reaches each other.
Saved on this phone as you type, in a backup, warns (never blocks) on text that looks like a Meshtastic channel key, shows every
stored string as text, and copies itself as plain text."""
import base64
import json

import pytest
from playwright.sync_api import expect

from .test_survival_topic import XSS, wait_hash

CC = '#/survival/tool/commscard'
KEY = 'fk.commsCard'
HELP = 'Write down how the group reaches each other. Keep a paper copy too.'
NEVER = 'Never type a channel key or password here.'
WARN = 'This looks like a channel key. Don’t keep keys here.'
# (stored field name, visible label), in the order the card shows and copies them
FIELDS = [('primary', 'Primary'), ('alternate', 'Alternate'), ('contingency', 'Contingency'), ('emergency', 'Emergency'),
          ('meshChannel', 'Meshtastic channel name'), ('handhelds', 'Handheld channels'), ('checkIns', 'Check-in times'),
          ('silent', 'If someone goes silent'), ('meeting', 'Meeting points'), ('notes', 'Notes')]

K16 = base64.b64encode(bytes(range(16))).decode()           # 24 characters, ends ==
K32 = base64.b64encode(bytes(range(100, 132))).decode()     # 44 characters, ends =
K16_URL = base64.urlsafe_b64encode(bytes(range(200, 216))).decode().rstrip('=')
K24 = base64.b64encode(bytes(range(24))).decode()           # 24 bytes: not a Meshtastic key length


def boot(page, app_url, hash_=CC, raw=None, night=False, init=''):
    page.set_default_timeout(4000)
    seed = {'fk.advAck': 'true', **({'fk.night': 'true'} if night else {}), **(raw or {})}
    page.add_init_script("if (!sessionStorage.getItem('seeded')) { sessionStorage.setItem('seeded', '1'); const d = %s;"
                         " for (const k in d) localStorage.setItem(k, d[k]); }" % json.dumps(seed) + init)
    page.goto(app_url + hash_)
    page.wait_for_function('window.FK && FK.survival && FK.survival.tools && FK.tools && FK.tools.confirm')


def field(page, label):
    return page.locator('#survPage').get_by_label(label, exact=True)


def stored(page):
    raw = page.evaluate('k => localStorage.getItem(k)', KEY)
    return None if raw is None else json.loads(raw)


def warning_of(page, label):
    f = field(page, label)
    ids = (f.get_attribute('aria-describedby') or '').split()
    return ' '.join(page.locator('#' + i).inner_text() for i in ids)


# ---------- The page ----------

def test_registered_after_the_other_tools_on_the_home_and_opens_with_its_help_lines(page, app_url):
    boot(page, app_url, '#/survival')
    assert page.evaluate('FK.survival.tools().map(t => [t.name, t.label])')[-1] == ['commscard', 'Comms card']
    btn = page.locator('#survTools button[data-key="u:commscard"]')
    assert btn.inner_text().startswith('Comms card')
    btn.click()
    wait_hash(page, CC)
    expect(page.locator('#survPage h2')).to_have_text('Comms card')
    text = page.inner_text('#survPage')
    assert HELP in text and NEVER in text
    assert text.index(HELP) < text.index('Primary')
    for _, label in FIELDS:
        assert field(page, label).input_value() == ''
    assert WARN not in text
    assert page.evaluate('FK.recent.all()') == ['u:commscard']


def test_fields_use_the_ordinary_keyboard(page, app_url):
    boot(page, app_url)
    for _, label in FIELDS:
        f = field(page, label)
        assert f.evaluate("e => e.tagName === 'TEXTAREA' || e.type === 'text'"), label
        assert f.get_attribute('inputmode') in (None, 'text'), label


def test_saves_on_this_phone_as_you_type_and_comes_back_after_a_reload(page, app_url):
    boot(page, app_url)
    want = {}
    for i, (k, label) in enumerate(FIELDS):
        want[k] = f'{label} value {i}' + ('\nsecond line' if k == 'notes' else '')
        field(page, label).fill(want[k])
        assert stored(page)[k] == want[k]   # saved with no button
    assert stored(page) == want
    page.reload()
    page.wait_for_function('window.FK && FK.survival && FK.survival.tools')
    for k, label in FIELDS:
        expect(field(page, label)).to_have_value(want[k])


def test_every_stored_string_is_shown_as_text(page, app_url):
    card = {k: f'{label} {XSS}' for k, label in FIELDS}
    boot(page, app_url, raw={KEY: json.dumps(card)})
    for k, label in FIELDS:
        expect(field(page, label)).to_have_value(card[k])
    assert page.locator('#survPage img').count() == 0
    assert page.evaluate('window.__xss') is None


@pytest.mark.parametrize('raw', ['"x"', '[]', 'null', '{nope', '5', json.dumps({'primary': 5, 'notes': ['a'], 'other': 'z'})])
def test_junk_in_storage_opens_an_empty_card(page, app_url, raw):
    boot(page, app_url, raw={KEY: raw})
    for _, label in FIELDS:
        assert field(page, label).input_value() == ''
    field(page, 'Primary').fill('Radio')
    assert stored(page)['primary'] == 'Radio' and 'other' not in stored(page)


def test_good_fields_kept_when_others_are_junk(page, app_url):
    boot(page, app_url, raw={KEY: json.dumps({'primary': 'Radio', 'alternate': 7, 'notes': 'n'})})
    assert field(page, 'Primary').input_value() == 'Radio'
    assert field(page, 'Alternate').input_value() == ''
    assert field(page, 'Notes').input_value() == 'n'


def test_storage_full_says_so_and_keeps_the_typing(page, app_url):
    boot(page, app_url, init="""
      const set = Storage.prototype.setItem;
      Storage.prototype.setItem = function (k, v) { if (k === 'fk.commsCard' && window.__full) throw new DOMException('full', 'QuotaExceededError'); return set.call(this, k, v); };""")
    page.evaluate('window.__full = true')
    field(page, 'Primary').fill('Radio')
    expect(page.locator('#survPage .cc-save')).to_contain_text('phone storage for Field Kit is full')
    assert field(page, 'Primary').input_value() == 'Radio'
    page.evaluate('window.__full = false')
    field(page, 'Primary').fill('Radio 2')
    expect(page.locator('#survPage .cc-save')).to_have_text('')
    assert stored(page)['primary'] == 'Radio 2'


# ---------- Key-like text: warned, still saved ----------

@pytest.mark.parametrize('text', [
    K16, K16.rstrip('='), K32, K32.rstrip('='), 'base64:' + K32, 'base64:' + K16,
    f'Key is {K32} for now', f'({K16})', f'{K16}.', K16_URL, f'Main\n{K32}\nend',
], ids=['16', '16-unpadded', '32', '32-unpadded', 'prefix-32', 'prefix-16', 'in-sentence', 'brackets', 'full-stop', 'url-safe', 'own-line'])
def test_key_like_text_warns_under_that_field_and_still_saves(page, app_url, text):
    boot(page, app_url)
    for label in ('Meshtastic channel name', 'Notes'):
        field(page, label).fill(text)
        expect(page.locator('#survPage')).to_contain_text(WARN)
        assert WARN in warning_of(page, label)
        assert WARN not in warning_of(page, 'Primary')
        assert stored(page)[dict((lb, k) for k, lb in FIELDS)[label]] == field(page, label).input_value()   # warned, still saved (a one-line field drops line breaks)
        field(page, label).fill('')
        assert WARN not in warning_of(page, label)


@pytest.mark.parametrize('text', [
    'AQ==', K24, 'counterrevolutionaries', 'x' + K16, K16 + 'x', K32 + '==', 'Channel 3 at 7 pm, then every 2 hours',
    'abcdefghijklmnopqrstuv',   # 22 letters whose last one leaves bits over: not what a 16-byte key encodes to
    K16.rstrip('=') + '=',
], ids=['default-key', '24-bytes', 'long-word', 'glued-before', 'glued-after', 'extra-padding', 'plain-plan', 'not-canonical', 'one-pad'])
def test_ordinary_text_gives_no_warning(page, app_url, text):
    boot(page, app_url)
    field(page, 'Notes').fill(text)
    assert stored(page)['notes'] == text
    assert WARN not in page.inner_text('#survPage')


def test_a_stored_key_like_value_is_warned_on_opening(page, app_url):
    boot(page, app_url, raw={KEY: json.dumps({'handhelds': K32})})
    assert WARN in warning_of(page, 'Handheld channels')
    assert page.locator('#survPage').get_by_text(WARN).count() == 1


# ---------- Copy ----------

CLIP_OK = "window.__copied = null; Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async t => { window.__copied = t; } } });"
CLIP_REFUSED = "Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async () => { throw new Error('refused'); } } });"
CLIP_NONE = "Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined });"


def test_copy_puts_the_card_as_plain_text_on_the_clipboard(page, app_url):
    boot(page, app_url, init=CLIP_OK)
    field(page, 'Primary').fill('Radio, main channel')
    field(page, 'Emergency').fill('  Whistle, three blasts  ')
    field(page, 'Notes').fill('Line one\nLine two')
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_have_text('Copied')
    assert page.evaluate('window.__copied') == 'Comms card\nPrimary: Radio, main channel\nEmergency: Whistle, three blasts\nNotes: Line one\nLine two'


def test_copy_sends_nothing_anywhere_else(page, app_url):
    boot(page, app_url, init=CLIP_OK)
    reqs = []
    page.on('request', lambda r: reqs.append(r.url))
    field(page, 'Primary').fill('Radio')
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_have_text('Copied')
    assert reqs == []


@pytest.mark.parametrize('init', [CLIP_REFUSED, CLIP_NONE], ids=['refused', 'no-clipboard'])
def test_copy_that_fails_says_so_and_shows_the_text_to_copy_by_hand(page, app_url, init):
    boot(page, app_url, init=init)
    field(page, 'Primary').fill('Radio ' + XSS)
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_contain_text('Couldn’t copy')
    expect(page.locator('#survPage .cc-out')).to_be_visible()
    assert page.locator('#survPage .cc-out').inner_text() == 'Comms card\nPrimary: Radio ' + XSS
    assert page.locator('#survPage img').count() == 0
    field(page, 'Primary').fill('Changed')   # the shown text would be out of date
    expect(page.locator('#survPage .cc-out')).to_be_hidden()
    expect(page.locator('#survPage .cc-copied')).to_have_text('')


def test_copy_of_an_empty_card_copies_nothing_and_says_so(page, app_url):
    boot(page, app_url, init=CLIP_OK)
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_contain_text('empty')
    assert page.evaluate('window.__copied') is None


# ---------- Size, width, night ----------

def test_every_field_and_button_is_at_least_48px_tall(page, app_url):
    boot(page, app_url)
    hs = page.evaluate("[...document.querySelectorAll('#survPage input, #survPage textarea, #survPage button')].map(e => [e.outerHTML.slice(0, 60), e.getBoundingClientRect().height])")
    assert len(hs) >= len(FIELDS) + 2   # ten fields, the pin star and Copy
    assert [h for h in hs if h[1] < 48] == []


@pytest.mark.parametrize('night', [False, True])
def test_fits_360px_in_day_and_night_with_warnings_and_the_copy_fallback_showing(page, app_url, night):
    boot(page, app_url, night=night, init=CLIP_REFUSED)
    assert (page.evaluate('document.documentElement.dataset.theme') == 'night') is night

    def fits():
        assert page.evaluate('document.documentElement.scrollWidth') <= 360
        over = page.evaluate("""[...document.querySelectorAll('#survPage *')].filter(el => {
            const r = el.getBoundingClientRect(); return r.width && (r.right > innerWidth + 0.5 || r.left < -0.5); }).map(el => el.outerHTML.slice(0, 80))""")
        assert over == []
    fits()
    long = 'W' * 300
    for i, (_, label) in enumerate(FIELDS):
        field(page, label).fill(K32 if i % 2 else long)
    expect(page.locator('#survPage').get_by_text(WARN)).to_have_count(len(FIELDS) // 2)
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-out')).to_be_visible()
    fits()
    for sel in ('.cc-never', '.cc-warn:not(:empty)', '.cc-out', 'textarea'):
        c = page.evaluate("s => { const c = getComputedStyle(document.querySelector('#survPage ' + s)); let b = c.backgroundColor, e = document.querySelector('#survPage ' + s);"
                          " while (b === 'rgba(0, 0, 0, 0)' && e.parentElement) { e = e.parentElement; b = getComputedStyle(e).backgroundColor; } return [c.color, b]; }", sel)
        assert c[0] != c[1], (sel, c)


# ---------- Backup and restore ----------

def open_menu(page):
    page.click('#menuBtn')
    page.wait_for_selector('#dlgMenu[open]')


def backup(page, tmp_path):
    open_menu(page)
    with page.expect_download() as d:
        page.click('#bkSave')
    path = tmp_path / 'b.json'
    d.value.save_as(path)
    page.click('#menuClose')
    return json.loads(path.read_text())


def restore(page, tmp_path, obj):
    path = tmp_path / 'pick.json'
    path.write_text(json.dumps(obj))
    open_menu(page)
    page.set_input_files('#bkFile', str(path))
    page.wait_for_selector('#bkConfirm:not([hidden])')
    page.click('#bkGo')
    expect(page.locator('#bkGo')).to_have_text('Confirm restore')
    page.evaluate('FK.tools.confirm.ignoreMs = 0')   # the bounce guard is not what this test is about
    with page.expect_navigation():
        page.click('#bkGo')
    page.wait_for_function('window.FK && FK.survival && FK.survival.tools')


def test_the_card_is_in_a_backup_and_a_restore_brings_it_back(page, app_url, tmp_path):
    boot(page, app_url)
    field(page, 'Primary').fill('Radio')
    field(page, 'Meeting points').fill('North gate\nOld barn')
    b = backup(page, tmp_path)
    assert json.loads(b['data'][KEY]) == {**{k: '' for k, _ in FIELDS}, 'primary': 'Radio', 'meeting': 'North gate\nOld barn'}
    page.evaluate('k => localStorage.removeItem(k)', KEY)
    restore(page, tmp_path, b)
    wait_hash(page, CC)
    expect(field(page, 'Primary')).to_have_value('Radio')
    expect(field(page, 'Meeting points')).to_have_value('North gate\nOld barn')


def test_a_backup_without_a_card_clears_the_card_on_restore(page, app_url, tmp_path):
    boot(page, app_url, raw={KEY: json.dumps({'primary': 'Old'})})
    restore(page, tmp_path, {'app': 'Field Kit', 'version': '7', 'saved': '2026-11-10T14:30:00.000Z', 'data': {'fk.pins': '[]'}})
    assert stored(page) is None
    expect(field(page, 'Primary')).to_have_value('')


# ---------- Search, pin ----------

def test_search_finds_the_card_by_its_own_words_and_opens_it(page, app_url):
    boot(page, app_url, '#/survival')
    page.click('#searchBtn')
    for words in ('comms card', 'comms plan', 'pace plan', 'card'):
        page.fill('#searchInput', words)
        expect(page.locator('#searchBody .sr-item[data-key="u:commscard"]')).to_have_count(1)
    page.click('#searchBody .sr-item[data-key="u:commscard"]')
    wait_hash(page, CC)
    expect(page.locator('#survPage h2')).to_have_text('Comms card')


def test_pin_star_pins_the_card(page, app_url):
    boot(page, app_url)
    page.click('#survPage .sv-head [data-act="pin"]')
    assert page.evaluate("FK.pins.has('u:commscard')") is True


def test_leaving_the_page_leaves_nothing_that_breaks(page, app_url):
    boot(page, app_url)
    field(page, 'Primary').fill('Radio')
    page.evaluate("FK.route.go('/survival')")
    wait_hash(page, '#/survival')
    page.evaluate("FK.route.go('/survival/tool/commscard')")
    wait_hash(page, CC)
    expect(field(page, 'Primary')).to_have_value('Radio')

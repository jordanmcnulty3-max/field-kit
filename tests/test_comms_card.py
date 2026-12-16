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
NEVER = 'Never type a channel key, channel name or password here.'
WARN = 'This looks like a channel key. Don’t keep keys here.'
LINK_WARN = 'This is a channel share link. It holds the key. Don’t keep it here.'
# (stored field name, visible label), in the order the card shows and copies them
FIELDS = [('primary', 'Primary'), ('alternate', 'Alternate'), ('contingency', 'Contingency'), ('emergency', 'Emergency'),
          ('handhelds', 'Handheld channels'), ('checkIns', 'Check-in times'),
          ('silent', 'If someone goes silent'), ('meeting', 'Meeting points'), ('notes', 'Notes')]

K16 = base64.b64encode(bytes(range(16))).decode()           # 24 characters, ends ==
K32 = base64.b64encode(bytes(range(100, 132))).decode()     # 44 characters, ends =
K16_URL = base64.urlsafe_b64encode(bytes(range(200, 216))).decode().rstrip('=')
K24 = base64.b64encode(bytes(range(24))).decode()           # 24 bytes: not a Meshtastic key length
KPLUS = base64.b64encode(bytes(range(240, 256))).decode()   # a 16-byte key with + and / in it
HEX16, HEX32 = bytes(range(16)).hex(), bytes(range(100, 132)).hex().upper()   # 32 and 64 hex digits


def share_link(psk):
    """A Meshtastic channel share link: the base64url (no padding) of a ChannelSet whose one channel holds psk, as the app makes it."""
    settings = b'\x12' + bytes([len(psk)]) + psk + b'\x1a\x05Group'          # ChannelSettings: psk (2), name (3)
    cs = b'\x0a' + bytes([len(settings)]) + settings + b'\x12\x06\x08\x01\x38\x01\x40\x03'   # settings (1), lora_config (2)
    return base64.urlsafe_b64encode(cs).decode().rstrip('=')


FRAG16, FRAG32 = share_link(bytes(range(16))), share_link(bytes(range(100, 132)))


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


FULL = """
      const set = Storage.prototype.setItem;
      Storage.prototype.setItem = function (k, v) { if (k === 'fk.commsCard' && window.__full) throw new DOMException('full', 'QuotaExceededError'); return set.call(this, k, v); };"""
IN_VIEW = """sel => { const w = document.querySelector(sel).getBoundingClientRect(), bar = document.querySelector('.tabbar').getBoundingClientRect(),
    top = document.querySelector('.top').getBoundingClientRect(); return w.height > 0 && w.bottom <= bar.top && w.top >= top.bottom; }"""


TOP_IN_VIEW = """sel => { const w = document.querySelector(sel).getBoundingClientRect(), bar = document.querySelector('.tabbar').getBoundingClientRect(),
    top = document.querySelector('.top').getBoundingClientRect(); return w.top >= top.bottom && w.top + 40 <= bar.top; }"""


def test_storage_full_is_said_next_to_the_field_being_typed_in_with_the_keyboard_up(page, app_url):
    """The line used to sit at the top of the card: typing in a lower field, it was off the screen and the typing was lost unseen."""
    page.set_viewport_size({'width': 360, 'height': 330})   # a phone with its keyboard open
    boot(page, app_url, init=FULL)
    page.evaluate('window.__full = true')
    for k, label in (('notes', 'Notes'), ('primary', 'Primary'), ('meeting', 'Meeting points')):
        f = field(page, label)
        f.click()
        page.keyboard.type('x')
        save = page.locator('#survPage .cc-save')
        expect(save).to_have_count(1)
        expect(save).to_contain_text('phone storage for Field Kit is full')
        assert save.evaluate("(e, k) => e.closest('.cc-field') === document.getElementById('cc-' + k).closest('.cc-field')"
                             " && e.nextElementSibling === document.getElementById('cc-' + k)", k), label
        page.wait_for_function(IN_VIEW, arg='#survPage .cc-save')
        page.wait_for_function(TOP_IN_VIEW, arg='#cc-' + k)           # and the field being typed in is not pushed out of sight
    assert stored(page) is None
    # Scrolled into view once, when it appears: typing on does not pull the page back to it
    page.evaluate('scrollBy(0, 70)')
    y = page.evaluate('scrollY')
    page.keyboard.type('yz')
    assert page.evaluate('scrollY') >= y


def test_a_new_warning_and_the_storage_full_line_on_one_keystroke_are_both_seen(page, app_url):
    page.set_viewport_size({'width': 360, 'height': 420})
    boot(page, app_url, init=FULL)
    page.evaluate('window.__full = true')
    for label in ('Primary', 'Notes'):
        f = field(page, label)
        f.click()
        f.fill(K32)                                   # one change: the key warning and the storage-full line both appear
        expect(page.locator('#survPage .cc-save')).to_contain_text('phone storage for Field Kit is full')
        page.wait_for_function(IN_VIEW, arg='#' + f.get_attribute('id') + 'Warn')
        page.wait_for_function(IN_VIEW, arg='#survPage .cc-save')
        f.fill('')


def test_typing_that_could_not_be_saved_is_saved_with_the_next_save_that_works(page, app_url):
    boot(page, app_url, raw={KEY: json.dumps({'emergency': 'Go to the meeting point'})}, init=FULL)
    page.evaluate('window.__full = true')
    field(page, 'Notes').fill('n1')
    field(page, 'Primary').fill('p1')
    expect(page.locator('#survPage .cc-save')).to_contain_text('phone storage for Field Kit is full')
    assert stored(page) == {'emergency': 'Go to the meeting point'}
    page.evaluate('window.__full = false')
    field(page, 'Alternate').fill('a1')
    expect(page.locator('#survPage .cc-save')).to_have_text('')
    got = stored(page)
    assert (got['notes'], got['primary'], got['alternate'], got['emergency']) == ('n1', 'p1', 'a1', 'Go to the meeting point')


def other_tab(page, app_url):
    other = page.context.new_page()
    other.goto(app_url + CC)
    other.wait_for_function('window.FK && FK.survival && FK.survival.tools')
    return other


def test_typing_in_one_field_never_undoes_another_tabs_edit_to_a_different_field(page, app_url):
    """Each keystroke used to save every field as this tab showed it. A field that was in focus here while the other tab changed
    it was not refreshed, so the next keystroke anywhere on this card put the old text back over the other tab's edit."""
    boot(page, app_url, raw={KEY: json.dumps({'notes': 'old notes'})}, init="window.__ev = 0; addEventListener('storage', () => { window.__ev++; });")
    other = other_tab(page, app_url)
    field(page, 'Notes').click()                      # in focus here, nothing typed
    field(other, 'Notes').fill('B notes')
    page.wait_for_function('window.__ev > 0')         # the other tab's save has reached this tab
    assert field(page, 'Notes').input_value() == 'old notes'   # never changed under the cursor
    field(page, 'Primary').click()                    # leaving Notes brings it up to date
    expect(field(page, 'Notes')).to_have_value('B notes')
    page.keyboard.type('P')
    got = stored(page)
    assert (got['notes'], got['primary']) == ('B notes', 'P')
    other.close()


def test_a_save_writes_only_the_field_typed_in(page, app_url):
    """Even when this tab never heard of the other tab's save (here its storage events are swallowed), typing in one field
    leaves the others as storage has them."""
    boot(page, app_url, raw={KEY: json.dumps({'notes': 'old notes'})},
         init="addEventListener('storage', e => e.stopImmediatePropagation(), true);")
    other = other_tab(page, app_url)
    field(other, 'Notes').fill('B notes')
    field(page, 'Primary').fill('P')
    assert field(page, 'Notes').input_value() == 'old notes'   # this tab still shows the old text
    got = stored(page)
    assert (got['notes'], got['primary']) == ('B notes', 'P')
    other.close()


def test_a_field_left_in_focus_in_a_background_tab_is_brought_up_to_date(page, app_url):
    """A tab that is not the one in front keeps its field "in focus": that field is refreshed like any other, or coming back and
    typing in it would put the old text over the other tab's edit."""
    boot(page, app_url, raw={KEY: json.dumps({'notes': 'old notes'})})
    other = other_tab(page, app_url)
    field(page, 'Notes').click()
    page.evaluate('document.hasFocus = () => false')   # this tab is now in the background (the test browser says every page is in front)
    field(other, 'Notes').fill('B notes')
    expect(field(page, 'Notes')).to_have_value('B notes')
    other.close()


def test_what_was_typed_here_after_the_other_tabs_edit_wins_for_that_field_only(page, app_url):
    boot(page, app_url)
    other = other_tab(page, app_url)
    field(page, 'Notes').click()
    field(other, 'Notes').fill('B notes')
    field(other, 'Primary').fill('B primary')
    expect(field(page, 'Primary')).to_have_value('B primary')
    page.keyboard.type('mine')                        # typed after B's edit: this text is the newer one
    field(page, 'Alternate').click()
    assert field(page, 'Notes').input_value() == 'mine'
    got = stored(page)
    assert (got['notes'], got['primary']) == ('mine', 'B primary')
    other.close()


def test_typing_that_could_not_be_saved_is_not_replaced_by_another_tabs_edit(page, app_url):
    boot(page, app_url, init=FULL)
    other = other_tab(page, app_url)
    page.evaluate('window.__full = true')
    field(page, 'Notes').fill('mine, not saved')
    field(page, 'Primary').click()                    # Notes loses focus with its text unsaved
    field(other, 'Notes').fill('theirs')
    field(other, 'Meeting points').fill('The barn')
    expect(field(page, 'Meeting points')).to_have_value('The barn')
    assert field(page, 'Notes').input_value() == 'mine, not saved'
    other.close()


def test_storage_cleared_in_another_tab_empties_the_card_here(page, app_url):
    boot(page, app_url, raw={KEY: json.dumps({'primary': 'Radio', 'notes': K32})})
    other = other_tab(page, app_url)
    expect(page.locator('#cc-notesWarn')).to_contain_text(WARN)
    other.evaluate('localStorage.clear()')
    expect(field(page, 'Primary')).to_have_value('')
    expect(field(page, 'Notes')).to_have_value('')
    expect(page.locator('#cc-notesWarn')).to_have_text('')
    other.close()


def test_nothing_is_saved_while_a_restore_is_replacing_storage(page, app_url):
    boot(page, app_url, raw={KEY: json.dumps({'primary': 'Radio'})})
    page.evaluate("FK.emit('restoring')")
    field(page, 'Primary').fill('typed during the restore')
    field(page, 'Notes').click()                      # nor is a field put back from storage under the person
    assert field(page, 'Primary').input_value() == 'typed during the restore'
    assert stored(page) == {'primary': 'Radio'}
    page.evaluate("FK.emit('restoreFailed')")
    page.keyboard.type('n')                           # the restore failed: the next save takes what was typed during it too
    assert stored(page) == {**{k: '' for k, _ in FIELDS}, 'primary': 'typed during the restore', 'notes': 'n'}


def test_the_card_listens_for_other_tabs_only_while_it_is_open(page, app_url):
    boot(page, app_url, '#/survival', init="""
      window.__st = new Set();
      const add = window.addEventListener, rem = window.removeEventListener;
      window.addEventListener = function (t, f, o) { if (t === 'storage') window.__st.add(f); return add.call(this, t, f, o); };
      window.removeEventListener = function (t, f, o) { if (t === 'storage') window.__st.delete(f); return rem.call(this, t, f, o); };""")
    before = page.evaluate('window.__st.size')
    for _ in range(3):
        page.evaluate("FK.route.go('/survival/tool/commscard')")
        wait_hash(page, CC)
        expect(field(page, 'Primary')).to_be_visible()
        assert page.evaluate('window.__st.size') == before + 1
        page.evaluate("FK.route.go('/survival')")
        wait_hash(page, '#/survival')
        page.wait_for_function('n => window.__st.size === n', arg=before)


# ---------- Key-like text: warned, still saved ----------

@pytest.mark.parametrize('text', [
    K16, K16.rstrip('='), K32, K32.rstrip('='), 'base64:' + K32, 'base64:' + K16,
    f'Key is {K32} for now', f'({K16})', f'{K16}.', K16_URL, f'Main\n{K32}\nend',
    'psk=' + K16, 'psk=' + K32, 'psk=' + K16.rstrip('='), 'key-' + KPLUS, 'key-' + K16_URL, 'key=' + K16_URL, f'channel psk={K32}, slot 0',
    HEX16, HEX32, '0x' + HEX16, '0X' + HEX32, f'--ch-set psk 0x{HEX32} --ch-index 1', f'psk={HEX16}',
    'Key.Pr/liUj2Uf9yt7boVKJLoA==',   # a key that starts "Pr/" straight after a word and a full stop is not a web address "Key.Pr/…"
], ids=['16', '16-unpadded', '32', '32-unpadded', 'prefix-32', 'prefix-16', 'in-sentence', 'brackets', 'full-stop', 'url-safe', 'own-line',
        'psk-16', 'psk-32', 'psk-16-unpadded', 'key-dash-plus-slash', 'key-dash-url-safe', 'key-equals-url-safe', 'psk-in-sentence',
        'hex-32', 'hex-64', 'hex-0x-32', 'hex-0X-64', 'hex-cli', 'hex-psk', 'word-dot-slash-key'])
def test_key_like_text_warns_under_that_field_and_still_saves(page, app_url, text):
    boot(page, app_url)
    for label in ('Alternate', 'Notes'):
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
    K16.rstrip('=') + '=', 'psk=AQ==', 'psk=' + K24, 'key-' + K24, HEX16[:-1], HEX16 + 'a', bytes(range(20)).hex(), 'x' + HEX16,
    'https://meshtastic.org/docs/configuration/radio/channels/', 'https://meshtastic.org/e/', 'well-known-and-long-hyphenated-words here',
    'notmeshtastic.org/e/#x', 'https://example.org/meshtastic.org/docs#x',
    # Web addresses whose last part happens to be shaped like a key: a group chat invite, a meeting link, a page id
    'https://chat.whatsapp.com/' + K16.rstrip('='), 'chat.whatsapp.com/' + K16.rstrip('='), 'Group chat: chat.whatsapp.com/' + K16_URL + ' (ask Sam)',
    'https://zoom.us/j/5551112222?pwd=' + K16_URL, 'link=https://chat.whatsapp.com/' + K16.rstrip('='), 't.me/+' + K16_URL,
    'https://example.org/page-' + HEX16, 'example.org/d/' + HEX32 + '/edit',
], ids=['default-key', '24-bytes', 'long-word', 'glued-before', 'glued-after', 'extra-padding', 'plain-plan', 'not-canonical', 'one-pad',
        'psk-default', 'psk-24-bytes', 'key-24-bytes', 'hex-31', 'hex-33', 'hex-40', 'hex-glued', 'docs-link', 'link-no-fragment', 'hyphens',
        'other-site', 'other-site-path', 'chat-invite', 'chat-invite-no-scheme', 'chat-invite-in-sentence', 'meeting-link', 'link-after-equals',
        'short-domain', 'hex-page-id', 'hex-id-no-scheme'])
def test_ordinary_text_gives_no_warning(page, app_url, text):
    boot(page, app_url)
    field(page, 'Notes').fill(text)
    assert stored(page)['notes'] == text
    assert page.locator('#survPage .cc-warn:not(:empty)').count() == 0   # neither the key warning nor the share-link one
    body = page.inner_text('#survPage')
    assert WARN not in body and LINK_WARN not in body


@pytest.mark.parametrize('text', [
    'https://chat.whatsapp.com/abc ' + K32, 't.me/abc\n' + HEX16, 'See example.org/plan then psk=' + K16, K16 + ' https://example.org/a',
    f'https://example.org/a ({K32})', K16.rstrip('=') + ' example.org/a x',
], ids=['after-link', 'hex-on-next-line', 'psk-after-link', 'before-link', 'brackets-after-link', 'unpadded-before-link'])
def test_a_key_next_to_a_web_address_still_warns(page, app_url, text):
    boot(page, app_url)
    field(page, 'Notes').fill(text)
    assert WARN in warning_of(page, 'Notes')


def test_a_share_link_next_to_another_web_address_still_warns(page, app_url):
    boot(page, app_url)
    field(page, 'Notes').fill('https://example.org/a https://meshtastic.org/e/#' + FRAG16)
    assert LINK_WARN in warning_of(page, 'Notes')


@pytest.mark.parametrize('text', [
    'https://meshtastic.org/e/#' + FRAG16, 'https://meshtastic.org/e/?add=true#' + FRAG32, 'http://www.meshtastic.org/e/#' + FRAG32,
    'meshtastic.org/e/#' + FRAG16, 'HTTPS://Meshtastic.org/e/?add=true#' + FRAG16, f'Our channel: https://meshtastic.org/e/#{FRAG32} (scan it)',
    'https://meshtastic.org/e/#CgMSAQESBggBOANAAw',   # a short fragment (default key) still is a share link
], ids=['16', 'add-true-32', 'http-www', 'no-scheme', 'capitals', 'in-sentence', 'short'])
def test_a_channel_share_link_warns_that_it_holds_the_key(page, app_url, text):
    boot(page, app_url)
    for label in ('Primary', 'Notes'):
        field(page, label).fill(text)
        expect(page.locator('#survPage')).to_contain_text(LINK_WARN)
        assert LINK_WARN in warning_of(page, label) and WARN not in warning_of(page, label)
        assert stored(page)[dict((lb, k) for k, lb in FIELDS)[label]] == text   # warned, still saved
        field(page, label).fill('')
        assert warning_of(page, label).strip() == ''


def test_the_meshtastic_channel_name_field_is_gone_and_a_stored_one_is_dropped(page, app_url):
    boot(page, app_url, raw={KEY: json.dumps({'primary': 'Radio', 'meshChannel': 'GrpNet'})})
    text = page.inner_text('#survPage').replace(NEVER, '')   # the standing line names the channel name only to say never type it
    assert 'channel name' not in text.lower() and 'GrpNet' not in text
    assert page.locator('#survPage .cc-never').inner_text() == NEVER
    assert page.locator('#survPage input, #survPage textarea').count() == len(FIELDS) == 9
    field(page, 'Notes').fill('n')
    assert 'meshChannel' not in stored(page) and stored(page)['primary'] == 'Radio'


@pytest.mark.parametrize('night', [False, True])
def test_a_warning_is_marked_as_a_warning_not_a_label_in_day_and_night(page, app_url, night):
    boot(page, app_url, night=night, raw={KEY: json.dumps({'notes': K32})})
    assert (page.evaluate('document.documentElement.dataset.theme') == 'night') is night
    w = page.locator('#survPage .cc-warn:not(:empty)')
    expect(w).to_have_count(1)
    assert w.inner_text().startswith('Warning:')
    assert w.locator('strong').inner_text() == 'Warning:'
    st = w.evaluate("e => { const c = getComputedStyle(e); return [c.borderTopWidth, c.borderTopStyle]; }")
    lab = page.locator('#survPage label[for="cc-notes"]').evaluate("e => getComputedStyle(e).borderTopStyle")
    assert st == ['2px', 'solid'] and lab == 'none', st


def test_the_warning_and_save_lines_change_only_when_their_text_does(page, app_url):
    boot(page, app_url, init="""
      const set = Storage.prototype.setItem;
      Storage.prototype.setItem = function (k, v) { if (k === 'fk.commsCard' && window.__full) throw new DOMException('full', 'QuotaExceededError'); return set.call(this, k, v); };""")
    field(page, 'Notes').fill(K32)
    expect(page.locator('#cc-notesWarn')).to_contain_text(WARN)
    page.evaluate("""window.__muts = 0; window.__full = true;
      for (const s of ['#cc-notesWarn', '#survPage .cc-save'])
        new MutationObserver(m => { window.__muts += m.length; }).observe(document.querySelector(s), { childList: true, characterData: true, subtree: true });""")
    field(page, 'Notes').press('End')
    page.keyboard.type(' ok now')
    expect(page.locator('#survPage .cc-save')).to_contain_text('phone storage for Field Kit is full')
    assert page.evaluate('window.__muts') == 1   # the storage-full line appeared once; the unchanged warning was left alone


def test_a_new_warning_is_scrolled_above_the_tab_bar_with_the_keyboard_up(page, app_url):
    page.set_viewport_size({'width': 360, 'height': 330})   # a phone with its keyboard open
    boot(page, app_url)
    for label in ('Notes', 'Primary', 'Meeting points'):
        f = field(page, label)
        f.click()
        f.fill(K32)
        page.wait_for_function("""id => { const w = document.getElementById(id).getBoundingClientRect(), bar = document.querySelector('.tabbar').getBoundingClientRect(),
            top = document.querySelector('.top').getBoundingClientRect(); return w.height > 0 && w.bottom <= bar.top && w.top >= top.bottom; }""",
                               arg=f.get_attribute('id') + 'Warn')
        page.wait_for_function(TOP_IN_VIEW, arg='#' + f.get_attribute('id'))   # the warning is above the field: the field stays in sight too
        f.fill('')


def test_a_warning_sits_between_the_label_and_its_field(page, app_url):
    """Above the field, not under it: a phone keeps the field being typed in above the keyboard, and what is just above it with it.
    Under the last field a warning could sit behind the keyboard with no way to scroll to it."""
    boot(page, app_url, raw={KEY: json.dumps({'primary': K16, 'notes': K32})})
    for k in ('primary', 'notes'):
        lab, warn, inp = (page.locator(sel).bounding_box() for sel in (f'#survPage label[for="cc-{k}"]', f'#cc-{k}Warn', f'#cc-{k}'))
        assert warn['height'] > 0
        assert lab['y'] + lab['height'] <= warn['y'] and warn['y'] + warn['height'] <= inp['y'], k
        assert page.evaluate("k => { const f = document.getElementById('cc-' + k).closest('.cc-field');"
                             " return [...f.children].map(e => e.tagName === 'P' ? e.id : e.tagName); }", k)[:2] == ['LABEL', f'cc-{k}Warn']


def test_every_message_line_is_a_status_line(page, app_url):
    boot(page, app_url)
    assert page.locator('#survPage .cc-warn').count() == len(FIELDS)
    for sel in ('.cc-warn', '.cc-save', '.cc-copied'):
        for el in page.locator('#survPage ' + sel).all():
            assert el.get_attribute('role') == 'status', sel
    for k, _ in FIELDS:
        assert page.locator(f'#cc-{k}').get_attribute('aria-describedby') == f'cc-{k}Warn'


def test_a_field_holds_at_most_2000_characters(page, app_url):
    boot(page, app_url, raw={KEY: json.dumps({'notes': 'a' * 1999 + 'bcdef', 'primary': 'p' * 2500})})
    for _, label in FIELDS:
        assert field(page, label).get_attribute('maxlength') == '2000', label
    assert field(page, 'Notes').input_value() == 'a' * 1999 + 'b'       # a longer stored value is cut on the way in
    assert len(field(page, 'Primary').input_value()) == 2000
    field(page, 'Alternate').fill('x')
    assert len(stored(page)['notes']) == 2000 and len(stored(page)['primary']) == 2000


def test_the_page_leaves_room_below_the_last_line_for_the_tab_bar(page, app_url):
    boot(page, app_url)
    page.evaluate('scrollTo(0, document.documentElement.scrollHeight)')
    gap = page.evaluate("""document.querySelector('.tabbar').getBoundingClientRect().top - document.querySelector('#survPage .cc-copy').getBoundingClientRect().bottom""")
    assert gap >= 0


def test_an_edit_in_another_tab_shows_here_without_losing_this_tabs_typing(page, app_url):
    boot(page, app_url)
    other = page.context.new_page()
    other.goto(app_url + CC)
    other.wait_for_function('window.FK && FK.survival && FK.survival.tools')
    field(page, 'Notes').click()
    page.keyboard.type('typing here')
    field(other, 'Primary').fill('Radio from B')
    field(other, 'Notes').fill('B notes')
    expect(field(page, 'Primary')).to_have_value('Radio from B')   # not focused here: refreshed
    expect(field(page, 'Notes')).to_have_value('typing here')       # focused here: kept
    page.keyboard.type('!')
    assert stored(page)['primary'] == 'Radio from B' and stored(page)['notes'] == 'typing here!'
    field(other, 'Handheld channels').fill(K32)
    expect(page.locator('#cc-handheldsWarn')).to_contain_text(WARN)   # a refreshed field is checked again
    page.evaluate("FK.route.go('/survival')")   # leaving the card stops listening: a later edit elsewhere breaks nothing here
    wait_hash(page, '#/survival')
    field(other, 'Primary').fill('Later')
    other.close()
    page.evaluate("FK.route.go('/survival/tool/commscard')")
    expect(field(page, 'Primary')).to_have_value('Later')


def test_multi_line_fields_show_four_lines(page, app_url):
    boot(page, app_url)
    for label in ('Handheld channels', 'Check-in times', 'If someone goes silent', 'Meeting points', 'Notes'):
        f = field(page, label)
        assert f.get_attribute('rows') == '4', label
        lh, inner = f.evaluate("e => { const c = getComputedStyle(e); return [parseFloat(c.lineHeight) || 1.2 * parseFloat(c.fontSize), e.clientHeight - parseFloat(c.paddingTop) - parseFloat(c.paddingBottom)]; }")
        assert inner >= 4 * lh - 1, (label, lh, inner)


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
    # a value's later lines are indented, so they don't read as fields of their own
    assert page.evaluate('window.__copied') == 'Comms card\nPrimary: Radio, main channel\nEmergency: Whistle, three blasts\nNotes: Line one\n  Line two'


def test_copy_indents_every_later_line_of_a_multi_line_field(page, app_url):
    boot(page, app_url, init=CLIP_OK)
    field(page, 'Handheld channels').fill('Main 3\nBackup 17\n\nHelp 9')
    field(page, 'Check-in times').fill('8 am')
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_have_text('Copied')
    assert page.evaluate('window.__copied') == 'Comms card\nHandheld channels: Main 3\n  Backup 17\n\n  Help 9\nCheck-in times: 8 am'


LEFT_OUT_1 = 'Left out 1 field that looks like a channel key or share link.'
LEFT_OUT_2 = 'Left out 2 fields that look like a channel key or share link.'


def test_copy_leaves_out_a_warned_field_and_says_so(page, app_url):
    boot(page, app_url, init=CLIP_OK)
    field(page, 'Primary').fill('Phones: text first')
    field(page, 'Notes').fill('Our channel: https://meshtastic.org/e/#' + FRAG16)
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_have_text('Copied. ' + LEFT_OUT_1)
    assert page.evaluate('window.__copied') == 'Comms card\nPrimary: Phones: text first'
    assert stored(page)['notes'].startswith('Our channel:')   # still kept on the card: warn, never block


def test_copy_keeps_a_field_that_holds_an_ordinary_web_address(page, app_url):
    """A group chat invite or a meeting link used to be taken for a key about one time in sixteen, and then left out of the copy."""
    boot(page, app_url, init=CLIP_OK)
    invite = 'https://chat.whatsapp.com/' + K16.rstrip('=')
    field(page, 'Alternate').fill(invite)
    field(page, 'Notes').fill('Call-in: https://zoom.us/j/5551112222?pwd=' + K16_URL)
    page.click('#survPage .cc-copy')
    expect(page.locator('#survPage .cc-copied')).to_have_text('Copied')
    text = page.evaluate('window.__copied')
    assert 'Alternate: ' + invite in text and 'pwd=' + K16_URL in text


def test_copy_leaves_out_every_warned_field_key_or_link(page, app_url):
    boot(page, app_url, init=CLIP_OK)
    field(page, 'Alternate').fill('psk=' + K16)
    field(page, 'Meeting points').fill('The old barn')
    field(page, 'Notes').fill('https://meshtastic.org/e/#' + FRAG32)
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_have_text('Copied. ' + LEFT_OUT_2)
    copied = page.evaluate('window.__copied')
    assert copied == 'Comms card\nMeeting points: The old barn'
    assert K16 not in copied and 'meshtastic.org/e/' not in copied


def test_copy_with_only_warned_fields_copies_nothing_and_says_so(page, app_url):
    boot(page, app_url, init=CLIP_OK)
    field(page, 'Notes').fill(K32)
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_have_text('Nothing was copied. ' + LEFT_OUT_1)
    assert page.evaluate('window.__copied') is None


def test_copy_that_fails_leaves_out_warned_fields_from_the_text_shown(page, app_url):
    boot(page, app_url, init=CLIP_REFUSED)
    field(page, 'Primary').fill('Radio')
    field(page, 'Notes').fill(HEX16)
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_contain_text('Couldn’t copy')
    expect(page.locator('#survPage .cc-copied')).to_contain_text(LEFT_OUT_1)
    assert page.locator('#survPage .cc-out').inner_text() == 'Comms card\nPrimary: Radio'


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
    page.set_viewport_size({'width': 360, 'height': 400})
    boot(page, app_url, init=init)
    field(page, 'Primary').fill('Radio ' + XSS)
    page.locator('#survPage').get_by_role('button', name='Copy', exact=True).click()
    expect(page.locator('#survPage .cc-copied')).to_contain_text('Couldn’t copy')
    expect(page.locator('#survPage .cc-out')).to_be_visible()
    page.wait_for_function("""() => { const o = document.querySelector('#survPage .cc-out').getBoundingClientRect(),
        bar = document.querySelector('.tabbar').getBoundingClientRect(); return o.height > 0 && o.bottom <= bar.top && o.top >= 0; }""")   # scrolled into view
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
    assert len(hs) >= len(FIELDS) + 2   # nine fields, the pin star and Copy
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


def test_the_restore_question_names_the_card(page, app_url, tmp_path):
    boot(page, app_url)
    path = tmp_path / 'pick.json'
    path.write_text(json.dumps({'app': 'Field Kit', 'version': '7', 'saved': '2026-11-10T14:30:00.000Z', 'data': {'fk.pins': '[]'}}))
    open_menu(page)
    page.set_input_files('#bkFile', str(path))
    expect(page.locator('#bkAsk')).to_contain_text('patient logs, the comms card and settings on this phone')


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

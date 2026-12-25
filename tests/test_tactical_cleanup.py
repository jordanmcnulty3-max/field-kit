"""Tactical clean-up: a wild GPS fix in a track, short grids, where a walked route starts, list taps during redraws, free
marker names, outlines that cross themselves, finishing an incomplete saved map, and wording (docs/tactical-cleanup-rulings.md)."""
import pytest
from playwright.sync_api import expect

from .tac import store, open_map, open_save, open_tool, set_fix, center
from .test_map import PNG

T0 = 1_800_000_000_000
M = 1 / 111195.08            # one metre of latitude, in degrees
HOME = (43.0, -76.0)


@pytest.fixture
def ready(page, app_url):
    open_map(page, app_url)
    return page


def record(page, fixes):
    """Start recording, then feed (metres north, seconds, accuracy); returns the recorded metres north."""
    page.evaluate('FK.map.openTrack()')
    page.click('#trkToggle')
    page.evaluate('fs => fs.forEach(f => FK._test.fix(f))',
                  [{'lat': 43 + n * M, 'lon': -76, 'acc': a, 't': T0 + int(s * 1000)} for n, s, a in fixes])
    return [round((p[0] - 43) / M) for p in page.evaluate('FK.map.track()')]


# ---------- one wild fix ----------

def test_one_wild_fix_is_not_recorded(ready):
    walk = [(1.4 * s, s, 5) for s in range(61)]
    walk[30] = (500, 30, 5)
    got = record(ready, walk)
    assert max(got) < 90 and got == sorted(got) and len(got) >= 7, got


def test_a_wild_fix_after_standing_still_is_not_recorded(ready):
    got = record(ready, [(0, s, 5) for s in range(600)] + [(400, 600, 5)] + [(0, s, 5) for s in range(601, 620)])
    assert got == [0]


def test_driving_is_recorded_in_full(ready):
    got = record(ready, [(30 * s, s, 5) for s in range(61)])
    assert got[0] == 0 and got[-1] >= 1770 and len(got) >= 59, got     # at most the last fix is still waiting for the next


def test_moving_on_after_a_gap_without_gps_is_recorded(ready):
    assert record(ready, [(0, 0, 5), (300, 300, 5), (315, 310, 5)]) == [0, 300, 315]


# ---------- short grids ----------

SHORT = """([s, a, b]) => { const p = GEO.parseShort(s, a, b); return p && [GEO.toMGRS(p.lat, p.lon).text, GEO.distance(p.lat, p.lon, a, b)]; }"""


@pytest.mark.parametrize('at', [(43.0, -76.0), (43.0, -78.001), (42.999, -77.999), (0.001, 9.0), (-33.5, 151.2), (60.0, 5.0)])
def test_short_grid_reads_back_the_full_one(ready, at):
    g = ready.evaluate('([a, b]) => GEO.toMGRS(a, b)', list(at))
    want = f"{g['gzd']} {g['sq']} "
    for s, exact in ((f"{g['e']} {g['n']}", True), (g['e'] + g['n'], True), (f"{g['e'][:3]} {g['n'][:3]}", False),
                     (f"{g['sq']} {g['e'][:4]} {g['n'][:4]}", False), (f"{g['sq'].lower()}{g['e']}{g['n']}", True)):
        text, d = ready.evaluate(SHORT, [s, *at])
        assert text.startswith(want) and d < (2 if exact else 80), (s, text, d)


def test_short_grid_takes_the_nearest_square_across_an_edge(ready):
    # 200 m west of a 100 km line, digits just east of it: the next square, not one 100 km back
    r = ready.evaluate("""() => { const p = GEO.fromUTM(18, 'N', 399800, 4761000); const t = GEO.toMGRS(GEO.fromUTM(18, 'N', 400300, 4761000).lat, GEO.fromUTM(18, 'N', 400300, 4761000).lon);
      const q = GEO.parseShort(t.e + ' ' + t.n, p.lat, p.lon); return GEO.distance(p.lat, p.lon, q.lat, q.lon); }""")
    assert 490 < r < 510


@pytest.mark.parametrize('s', ['', '12 34', '1234', '123 45', '12345', '43 -76', '43.0 76.0', '1234567890123', 'VN', 'hello', '18T VN 12345 67890'])
def test_not_a_short_grid(ready, s):
    assert ready.evaluate("s => GEO.parseShort(s, 43, -76)", s) is None


def test_go_to_a_short_grid_says_the_full_one(ready):
    center(ready, 43.0, -76.0, z=13)
    full = ready.evaluate('GEO.toMGRS(43.01, -76.01)')
    open_tool(ready, 'goto')
    ready.fill('#gtInput', f"{full['e']} {full['n']}")
    ready.click('#gtGo')
    expect(ready.locator('#toast')).to_have_text(f"Nearest match: {full['text']}")
    c = ready.evaluate('(() => { const c = FK.leafletMap().getCenter(); return GEO.distance(c.lat, c.lng, 43.01, -76.01); })()')
    assert c < 5


def test_a_short_grid_on_a_whole_country_map_is_not_guessed(ready):
    center(ready, 39.5, -98.35, z=4)
    open_tool(ready, 'goto')
    ready.fill('#gtInput', '123 678')
    ready.click('#gtGo')
    expect(ready.locator('#gtMsg')).to_have_text('Zoom in to your area first, or type the full grid.')
    ready.click('#gtCancel')
    set_fix(ready, *HOME)                         # a position settles it
    center(ready, 39.5, -98.35, z=4)
    open_tool(ready, 'goto')
    ready.fill('#gtInput', '123 678')
    ready.click('#gtGo')
    expect(ready.locator('#toast')).to_contain_text('Nearest match: 18T ')


# ---------- walking a route starts at the nearest point ----------

def walk(page, app_url, pts, at):
    store(page, shapes=[{'id': 's1', 'type': 'route', 'name': 'Creek', 'pts': [[43 + n * M, -76] for n in pts], 't': 1}])
    open_map(page, app_url)
    if at is not None:
        set_fix(page, 43 + at * M, -76)
    page.evaluate("FK.mapTools.editShape('s1')")
    page.click('#shWalk')
    return page.evaluate('FK.tac.target().i')


@pytest.mark.parametrize('pts, at, want', [
    ([0, 500, 1000, 1500], None, 0),              # no position: the start
    ([0, 500, 1000, 1500], 980, 2),               # part way along: the nearest
    ([0, 500, 1000, 1500], -400, 0),
    ([0, 500, 1000, 500, 20], 15, 0),             # out and back, standing at the start: not the end
    ([0, 500, 1000, 490, 0], 495, 1),             # out and back, part way: the outward leg
    ([0, 500, 1000, 1500], 1600, 0),              # at the far end: from the start, as before (nothing would be left to walk)
])
def test_walk_starts_at_the_nearest_point(page, app_url, pts, at, want):
    assert walk(page, app_url, pts, at) == want
    expect(page.locator('#toast')).to_have_text(
        'Walking Creek. Open Position for the arrow.' if want == 0 else f'Walking Creek from point {want + 1}, the nearest. Open Position for the arrow.')


def test_an_old_position_does_not_choose_the_point(page, app_url):
    store(page, shapes=[{'id': 's1', 'type': 'route', 'name': 'Creek', 'pts': [[43 + n * M, -76] for n in (0, 500, 1000)], 't': 1}])
    open_map(page, app_url)
    page.evaluate('m => FK._test.fix({ lat: 43 + 500 * m, lon: -76, t: Date.now() - 600000 })', M)
    page.evaluate("FK.mapTools.editShape('s1')")
    page.click('#shWalk')
    assert page.evaluate('FK.tac.target().i') == 0


# ---------- the markers list keeps still under a finger ----------

def test_a_redraw_waits_for_the_finger(page, app_url):
    store(page, wps=[{'id': 'a', 'name': 'Near', 'lat': 43.001, 'lon': -76, 't': 1}, {'id': 'b', 'name': 'Far', 'lat': 43.01, 'lon': -76, 't': 2}])
    open_map(page, app_url)
    set_fix(page, *HOME)
    page.click('#mList')
    row = page.locator('#lsList [data-id="a"]')
    box = row.bounding_box()
    page.mouse.move(box['x'] + 60, box['y'] + 20)
    page.mouse.down()
    page.evaluate("window._row = document.querySelector('#lsList [data-id=a]'); FK.tac.addMarker({ lat: 43.0001, lon: -76, name: 'New' })")
    assert page.evaluate('_row.isConnected')
    page.mouse.up()
    expect(page.locator('#dlgMarker')).to_be_visible()
    expect(page.locator('#mkName')).to_have_value('Near')


def test_a_redraw_held_back_runs_when_the_finger_lifts(page, app_url):
    store(page, wps=[{'id': 'a', 'name': 'Near', 'lat': 43.001, 'lon': -76, 't': 1}])
    open_map(page, app_url)
    page.click('#mList')
    box = page.locator('#lsTitle').bounding_box()
    page.mouse.move(box['x'] + 5, box['y'] + 5)
    page.mouse.down()
    page.evaluate("FK.tac.addMarker({ lat: 43.0001, lon: -76, name: 'New' })")
    expect(page.locator('#lsList li')).to_have_count(1)
    page.mouse.up()
    expect(page.locator('#lsList li')).to_have_count(2)


# ---------- names, wording ----------

def test_a_default_name_is_never_one_already_in_use(ready):
    names = ready.evaluate("""() => { const add = n => FK.tac.addMarker({ lat: 43, lon: -76, name: n }); const a = add(), b = add(), c = add();
      FK.tac.removeMarker(a.id); add(); return FK.tac.markers().map(w => w.name); }""")
    assert names == ['WP 2', 'WP 3', 'WP 4']
    ready.click('#mMark')
    expect(ready.locator('#mkName')).to_have_value('WP 5')
    ready.evaluate("""() => { const f = n => FK.tac.addMarker({ lat: 43, lon: -76, name: n, kind: 'friend' }); const x = f('Friend 1'); f('Friend 2'); FK.tac.removeMarker(x.id); }""")
    ready.click('#dlgMarker .mk-kind[data-kind="friend"]')
    expect(ready.locator('#mkName')).to_have_value('Friend 3')


def test_leaving_an_existing_marker_does_not_read_like_deleting_it(page, app_url):
    store(page, wps=[{'id': 'a', 'name': 'Camp', 'lat': 43, 'lon': -76, 't': 1}])
    open_map(page, app_url)
    page.evaluate("FK.markers.edit('a')")
    page.fill('#mkNote', 'typed')
    page.keyboard.press('Escape')
    expect(page.locator('#cfTitle')).to_have_text('Discard your changes?')
    expect(page.locator('#cfText')).to_have_text('The marker stays as it was.')


# ---------- an outline that crosses itself has no size ----------

BOW = [[43, -76], [43.01, -75.99], [43.01, -76], [43, -75.99]]
BOX = [[43, -76], [43.01, -76], [43.01, -75.99], [43, -75.99]]


def test_crosses(ready):
    assert ready.evaluate('p => TGEOM.crosses(p)', BOW) is True
    assert ready.evaluate('p => TGEOM.crosses(p)', BOX) is False
    assert ready.evaluate('p => TGEOM.crosses(p)', BOX[:3]) is False
    line = [[a, 179.995 if b == -76 else -179.995] for a, b in BOX]      # the same box over the date line
    assert ready.evaluate('p => TGEOM.crosses(p)', line) is False
    a, b = ready.evaluate('([p, q]) => [TGEOM.areaM2(p), TGEOM.areaM2(q)]', [BOX, line])
    assert abs(a - b) / a < 0.001


def test_a_crossed_area_shows_no_size(page, app_url):
    store(page, shapes=[{'id': 's1', 'type': 'area', 'name': 'Bow', 'pts': BOW, 't': 1}])
    open_map(page, app_url)
    page.evaluate("FK.mapTools.editShape('s1')")
    expect(page.locator('#shInfo')).to_contain_text('Area not shown: the outline crosses itself')
    assert ' ha' not in page.locator('#shInfo').inner_text()
    assert page.evaluate('FK.shapes.summary(FK.tac.shapes()[0])') == 'Outline crosses itself'


# ---------- an incomplete saved map can be finished ----------

def test_finish_fills_the_same_saved_map(page, app_url):
    bad = {'on': True}

    def tile(route):
        if route.request.resource_type == 'fetch' and '/tile/13/' in route.request.url and bad['on']:
            route.fulfill(status=500, body='', headers={'access-control-allow-origin': '*'})
        else:
            route.fulfill(status=200, content_type='image/png', body=PNG, headers={'access-control-allow-origin': '*'})
    page.route('https://basemap.nationalmap.gov/**', tile)
    open_map(page, app_url)
    center(page, *HOME, z=15)
    open_save(page)
    page.select_option('#saveZ', '13')
    page.fill('#saveName', 'Woods')
    page.click('#saveGo')
    status = page.locator('#saveStatus')
    expect(status).to_contain_text('Press Finish beside it', timeout=60000)
    before = page.evaluate("JSON.parse(localStorage['fk.areas'])")
    assert len(before) == 1 and before[0]['partial'] is True
    row = page.evaluate("""() => { const li = document.querySelector('#areaList li').getBoundingClientRect(), n = document.querySelector('#areaList b').getBoundingClientRect();
      return [Math.max(...[...document.querySelectorAll('#areaList button')].map(b => b.getBoundingClientRect().right)) <= li.right + .5, n.height]; }""")
    assert row[0] and row[1] < 30, row            # the three buttons fit at 360 px and leave the name its room
    bad['on'] = False
    page.click('#saveClose')
    center(page, 44.0, -75.0, z=10)               # the map has moved on: Finish still fills the saved one
    open_save(page)
    page.click('#areaList [data-area="finish"]')
    expect(status).to_have_text('Saved Woods. It works offline now.', timeout=30000)
    after = page.evaluate("JSON.parse(localStorage['fk.areas'])")
    assert len(after) == 1 and after[0]['partial'] is False
    assert {k: after[0][k] for k in ('id', 'name', 's', 'w', 'n', 'e', 'zMax', 'tiles')} == {k: before[0][k] for k in ('id', 'name', 's', 'w', 'n', 'e', 'zMax', 'tiles')}
    expect(page.locator('#areaList [data-area="finish"]')).to_have_count(0)


# ---------- Save as route keeps the route on screen ----------

def test_a_track_saved_as_a_route_stays_on_screen_at_the_next_fix(page, app_url):
    store(page, track=[[43.2 + i * 0.001, -76, None, T0 + i * 60000] for i in range(5)])
    open_map(page, app_url)
    set_fix(page, *HOME)
    page.evaluate('FK.map.openTrack()')
    page.click('#trkRoute')
    set_fix(page, *HOME)
    expect(page.locator('#mLocate')).to_have_attribute('aria-pressed', 'false')
    page.wait_for_function('FK.leafletMap().getCenter().lat > 43.19')

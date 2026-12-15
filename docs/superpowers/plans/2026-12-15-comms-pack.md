# Comms Pack (v7.13) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Ship the sixth Survival content pack: fifteen source-checked topics in the "Comms" category and the comms
card tool, released as v7.13.

**Spec:** `docs/superpowers/specs/2026-12-15-comms-pack-content-plan.md`, under
`docs/superpowers/specs/2026-11-17-v7-survival-knowledge-center-design.md` (sections 5 and 6 bind). The writer and
reviewer procedure is the **Content contract** at the end of `docs/superpowers/plans/2026-11-19-food-at-home-pack.md`,
read with "v7.13" for "v7.5" and the differences below.

**Tech stack:** vanilla JS on `window.FK`, Python build and validator, `unittest` + pytest/Playwright at 360x640.
Branch `comms-pack`, from `main` at v7.12 (`7b9dfb8`).

## Global Constraints

- Edit `src/`, `figs/`, `tools/`, `tests/`, `docs/`, `build.py` only. Before each push run `python3 build.py` and
  commit the rebuilt root files (status rule 3: a GitHub check fails unless the root matches a fresh build).
- The repository is public: never the group's home town ("Central New York"); no channel key, password or channel
  name; test coordinates at 43.0, -76.0.
- Every number (frequency, power, range, battery life, distance, fee, time) and every rule comes from a source that
  was opened and is recorded in `docs/content-review.md` under a "Comms pack (v7.13)" heading. Built-in WebSearch,
  then WebFetch of URLs exactly as a search returned them; never a constructed URL (it can stall on an approval
  only Jordan can answer); no Firecrawl or Bright Data. Confirm each page is the one asked for. Nothing from memory
  when a page fails; say so in the report.
- Source order: for Meshtastic, meshtastic.org docs and the official release notes; for rules, FCC pages and eCFR
  (Parts 95 and 97); for alerts and news, NOAA/NWS, FEMA, Ready.gov, CISA; for EMP, CISA, DHS, FEMA, EMP Commission
  (with year); US Army manuals and ATPs (with year) only for points civilian sources do not cover. Where sources
  disagree, the more cautious is used and the question is logged.
- **Meshtastic topics** carry `asOf` (YYYY-MM-DD) and name in the sources the firmware and app versions checked.
  Topics `surv-comms-private-channel`, `surv-comms-radio-setup` and `surv-comms-range` start their first section
  with the paragraph "These steps come from Meshtastic's own guides and have not yet been tried on the group's
  radios." (exact).
- **The v7.11 private-channel rule binds** (spec 7): read `docs/comms-rulings.md` and "What's in v7.11" in the
  status doc. Never suggest a public primary with a private second channel. Say "Radio link (testing)" for the
  Settings switch, "Radio", "Teammate", "Marker" as the app does.
- Federal rules are stated only in `surv-comms-handhelds` (licences, emergency exception) and
  `surv-comms-channel-plan` (frequencies, channel numbers), each "in normal times", naming the FCC page. Others link.
- One rule, one owner (spec 7). Checked topics are not reworded; a link block may be added to
  `surv-signal-for-rescue` and `surv-fallout-get-ready` only.
- A sentence with no source is left out, or labelled in the visible text as the app's own caution AND logged in
  section D.
- No 911 or dial control. No internal wording in user-visible text (question numbers, "Task", "batch", "ruling"),
  including source lines. US units first, metric in brackets. Plain, direct voice; imperative steps. Nothing
  advising action against a person; direction finding is mentioned only as a reason to keep transmissions short.
- Topics in `comms` carry no `where` or `when` tag. Tables fit 360 px or scroll with the "Swipe sideways" cue.
- Search (status rule 13): the first five on screen for the 123 searches in
  `tests/fixtures/search_v77_on_screen.json` do not change without a ruling; `GUARD_V77` may shrink, not grow;
  keywords stay narrow; check a new title's words as searches.
- Workers stage only their own files by name; never `git add -A`; no stash, reset, rebase or amend. Record docs
  merge by union.
- Tests: `python3 -m unittest tests.test_validate`, then the suite in chunks (status rule 7). Commit after every
  task with the session's attribution trailer.
- Question numbers in `docs/decisions-for-jordan.md` section D: Task 2 uses 220 to 234, Task 3 uses 235 to 249,
  Task 4 uses 250 to 264, Tasks 5 onward use 265 onward.
- Decisions made without asking go in `docs/v7.13-rulings.md`, each with its cost if wrong, plus a Deferred list
  starting with: comms kit checklist; texting through Field Kit (Comms release 2); routes and areas over the radio.

## Review Focus

1. Private channel: nothing in the pack lets a reader end with a public primary channel, or think a private second
   channel is enough; the default key is never presented as private.
2. Licences: every licensed-service statement says what the FCC page says, "in normal times", and the emergency
   exception is quoted, not paraphrased loosely.
3. Range: no figure beyond what a source gives; 20 to 50 miles is answered with what it takes, not promised.
4. EMP: nothing promises a device will survive; shielded storage as sourced; unknowns said plainly.
5. Comms card: no key stored by design; key-like text warned; strings set as text; in backup; works offline;
   rows at least 48 px; fits 360 px day and night; no flex: 1 in an mk-sheet.
6. Search and home: `surv-comms-start` leads the category; "radio", "meshtastic", "channel", "ham", "gmrs",
   "frs", "emp", "repeater", "signal", "weather radio" each show a `comms` page in the first three, while "signal"
   still shows `surv-signal-for-rescue` and the SOS light in the first five; pinned first-fives unchanged or ruled.

## File map

| File | Responsibility |
|---|---|
| `src/survival/surv-comms-*.json` | fifteen new topics |
| `src/survival/surv-signal-for-rescue.json`, `surv-fallout-get-ready.json` | one link block each, nothing else |
| `src/survival.js` | `LEADS` gains `surv-comms-start` |
| `src/search.js` | `PACKS` gains `{ topic: 'comms', hub: 's:surv-comms-start', protocols: [], checklists: [] }` |
| `src/survival-tools.js` (+ `src/tooldata/commscard.json` only if wording lives in data) | the comms card |
| `src/app.js` | nothing unless backup needs the card's key listed |
| `figs/figs.py` | up to two diagrams |
| `tests/…` | shipped-data, home, search, tool, figure tests |
| `docs/content-review.md`, `docs/decisions-for-jordan.md`, `docs/v7.13-rulings.md` | records |

Topic ids and titles are fixed by spec section 4.

### Task 1: category lead and search pack (code)
- [ ] Failing tests: the Comms section shows `surv-comms-start` first once it exists (no error while it does not);
  every id in `PACKS` exists; Comms topics index after all older pages. Implement. Full suite. Commit.

### Task 2: Batch A, Meshtastic core
Topics `surv-comms-meshtastic`, `surv-comms-private-channel`, `surv-comms-radio-setup`, `surv-comms-range`,
`surv-comms-power`. Content contract. Model topic `src/survival/surv-food-still-good.json`; long how-to
`src/survival/surv-wood-stoves-fireplaces.json`. The writer also reports: the firmware and app versions checked;
every menu path with its source page; every range figure with its conditions. Reviewer also checks Review Focus 1
and 3 and the "not yet tried" paragraph.

### Task 3: Batch B, other radios (after Task 2)
`surv-comms-handhelds`, `surv-comms-channel-plan`, `surv-comms-news`, `surv-comms-procedure`. Reviewer also
checks Review Focus 2 and every frequency against the FCC table.

### Task 4: Batch C, plan, signals, hardening (after Task 2; beside Task 3)
`surv-comms-start` (hub: links every comms topic by id and title, and `u:commscard`), `surv-comms-group-plan`,
`surv-comms-signals`, `surv-comms-discipline`, `surv-comms-emp`, `surv-comms-phones`; link blocks in
`surv-signal-for-rescue` and `surv-fallout-get-ready`. Reviewer also checks Review Focus 4.

### Task 5: the comms card (code, beside Tasks 2 to 4)
Spec section 5. Tests first (save and reload; backup round trip; key-like warning; text not HTML; 360 px; night;
Copy). Code review, then a separate tester who drives it at 360x640.

### Task 6: diagrams (after Tasks 2 to 4)
Spec section 8.

### Task 7: home, links, search
Review Focus 6; every link resolves and its label equals the target title; compare the pinned searches with the
pre-content build; fix by narrowing keywords; rulings for any change.

### Task 8: whole-pack read, whole-branch review, release v7.13
Whole-pack read (contradictions, owners, unsourced figures, internal wording, home town); final drive at 360x640
day and night as (a) the group organiser setting up five radios for the first time, (b) someone whose phone has no
signal after an ice storm wanting news, (c) a teammate who has gone silent for six hours, (d) a person buying
handheld radios for a family with no licence. One fix wave; one re-check. Then `APP_VERSION = '7.13'`,
`VERSION = 'fieldkit-v7.13'`, `python3 build.py --release .`, full suite, squash onto `main` (fetch `main` first),
push, confirm the deployment, update the status doc.

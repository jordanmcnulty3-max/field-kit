# Comms pack: content plan (v7.13)

Date: 2026-12-15. Sixth Survival content pack under `2026-11-17-v7-survival-knowledge-center-design.md` (the v7
design), whose sections 5 and 6 bind everything here. Built like the food from the land pack
(`2026-11-19-food-from-the-land-pack-content-plan.md` and its plan); the writer and reviewer procedure is the
"Content contract" at the end of `../plans/2026-11-19-food-at-home-pack.md`, with the differences in this pack's
plan. Calls made without asking are in section 10; decisions made during the build go in `docs/v7.13-rulings.md`.

This is the Survival content pack (radios, signals, the group's private channel). It is **not** Comms release 2
(texting through the app), which stays on the roadmap.

## 1. Intent

Jordan (2026-11-26 and 2026-12-15): asked for a topic list to cut, then said **"Keep all and continue building"**
on the sixteen items below. **No radios have arrived** (2026-12-15). The group is about 10 to 15 people around
Central New York on a mix of Android and iPhone; the plan is Meshtastic radios (ThinkNode M1 considered) with
Field Kit's radio link (v7.11, behind the "Radio link (testing)" switch). Jordan wants range of 20 to 50 miles
(asked 2026-11-22, not yet answered: topic 6 answers it).

The pack's first job is that the group can still reach each other, and hear the outside world, when phones and
internet are down. Its second is that setting up the radios is done right the first time (a private channel, not
the public default), and that nothing the group sends gives away more than it means to.

## 2. Goals, non-goals, anti-goals

- **Goals:** a group can write a comms plan (primary, alternate, contingency, emergency; check-in times; what to
  do when someone goes silent) and keep it on each phone; set up Meshtastic radios with a private primary channel
  and share it by QR on Android and iPhone; know what a Meshtastic radio can and cannot do, and what range to
  expect; know what it takes to reach 20 to 50 miles; keep radios powered; choose handheld radios knowing which
  need a licence; agree a handheld channel plan; get news from outside with receive-only gear; signal within the
  group without radios; talk on a radio briefly and clearly; keep transmissions from giving the group away;
  protect spare electronics from an electromagnetic pulse as far as sources support; use phones well when
  networks are partly up.
- **Non-goals:** texting through Field Kit (Comms release 2); any change to the radio link code; channel set-up
  inside Field Kit; antenna building with measurements no source gives; ham exam study; encryption beyond what
  Meshtastic itself does; scanning for or listening to anyone's private communications; radio direction finding
  as a way to find people.
- **Anti-goals:** any channel key, password or the group's channel name in the repo; a frequency, power level,
  range, battery life or licence fee nobody sourced; a federal rule stated from memory or without "in normal
  times"; advice to transmit on a licensed service without a licence outside the emergency exception as the
  source states it; a Meshtastic menu path given as tried when nobody has tried it; anything that contradicts the
  app's own private-channel rule (v7.11); text advising action against a person; "this radio will survive an
  EMP" without a source saying so; anything that names the group's home town.

## 3. Approach

A new Survival category of topics with a hub (the pattern of v7.2 to v7.7), plus one small tool, the comms card
(item 16). One release, v7.13. Meshtastic set-up pages are written from Meshtastic's own documentation, each
carrying an "As of" date that names the firmware and app versions checked, and a visible line that the steps have
not yet been tried on the group's radios (section 7).

## 4. Survival topics (category `comms`, "Comms", already in `CATS` after `land`)

| # | id | Title | Notes |
|---|---|---|---|
| 1 | `surv-comms-start` | Comms: where to start | **Hub.** Primary, alternate, contingency, emergency (PACE) for a household group; what each kind of gear is for; links to every topic and the comms card. |
| 2 | `surv-comms-group-plan` | The group's comms plan | Check-in times, listening windows to save battery, what to do when someone goes silent, meeting points if all radios fail, keeping the plan on paper too. **Owner of check-in practice.** Links the comms card. |
| 3 | `surv-comms-meshtastic` | What a Meshtastic radio can and can't do | Mesh, hops, line of sight, typical ranges as sourced, battery, GPS, what the encryption covers and does not (position precision, metadata), one app per radio, iPhone uses the Meshtastic app, how Field Kit fits (radio link switch). |
| 4 | `surv-comms-private-channel` | Set up the private channel and share it by QR | Android and iPhone Meshtastic app; primary channel with a random key; share by QR; check every radio; never post the QR. Agrees with the v7.11 private-channel rule. **Not yet tried on a radio.** |
| 5 | `surv-comms-radio-setup` | Radio set-up and housekeeping | Region (US), firmware updates, device role, position settings, node list reset, naming radios. **Owner of node list reset.** **Not yet tried on a radio.** |
| 6 | `surv-comms-range` | Range and repeaters | Line of sight, antenna height, high ground, a relay radio (router/repeater role), solar relay, hop limit, what 20 to 50 miles takes. **Owner of range figures.** **Not yet tried on a radio.** |
| 7 | `surv-comms-power` | Keeping radios powered | Batteries, power banks, solar, cold weather, battery saving settings as sourced. Links to the existing generator and fuel topics; never restates their carbon monoxide rules. |
| 8 | `surv-comms-handhelds` | Handheld radios: FRS, GMRS, MURS, CB and ham | What each is, licence or not (FCC), power and range as sourced, who should buy what. **Owner of licence rules**, each "in normal times", and of the emergency exception as the FCC states it. |
| 9 | `surv-comms-channel-plan` | A channel plan for handhelds | Main, backup and emergency channels, why "privacy codes" are not private, writing it on the comms card. Frequencies only from an FCC table. |
| 10 | `surv-comms-news` | News from outside | NOAA Weather Radio, emergency broadcasts on AM and FM, shortwave, scanners (receive only; legal limits stated in normal times). Agrees with `surv-fallout-get-ready` on the radio to keep. |
| 11 | `surv-comms-signals` | Signals within the group | Whistle and light codes, hand and arm signals, notes and marks at a rally point. `surv-signal-for-rescue` stays in Basics, unchanged, and is linked. |
| 12 | `surv-comms-procedure` | Talking on the radio | Phonetic alphabet, procedure words, a short message shape, radio checks; links the Tactical reports. |
| 13 | `surv-comms-discipline` | Radio discipline | Any transmission can be heard and located; keep it short; no positions or plans on a public channel; what Meshtastic shares by default. Defensive only. |
| 14 | `surv-comms-emp` | EMP and protecting electronics | What an electromagnetic pulse is and what it can damage, as the federal sources say; shielded storage of spares; what is unknown. **Owner of EMP.** |
| 15 | `surv-comms-phones` | Phones when networks are partly up | Text rather than call, emergency alerts, saving battery, offline maps already in Field Kit. |

## 5. Tool: the comms card (item 16)

> **As built, this section is out of date in three places** (see `docs/v7.13-rulings.md`): there is no Meshtastic
> channel name field; the standing line is "Never type a channel key, channel name or password here."; and the
> warning shows between a field's label and the field (v7.14), also for a channel share link and a key in hex.

`u:commscard`, label "Comms card", a Survival tool like the water planner. One card per phone: free-text fields
for Primary, Alternate, Contingency and Emergency ways to reach the group, Meshtastic channel name, Handheld
channels, Check-in times, If someone goes silent, Meeting points, and Notes. Saved on this phone; included in a
backup (it holds no key). A standing line: "Never type a channel key or password here." If a field holds text
that looks like a Meshtastic key (a base64 string of 16 or 32 bytes, with or without the `base64:` prefix), the
card says so under the field and still saves (warn, not block). Every string is set as text. A Copy button copies
the card as plain text for writing on paper; no QR, no sending over the radio. Wording and help come from topics 2
and 9; the tool states no rule of its own.

## 6. Emergency

No protocol changes. The emergency exception for licensed radio services is stated in topic 8 only.

## 7. Rules this pack must agree with

- **The v7.11 private-channel rule.** Field Kit sends and shows nothing unless the radio's primary channel (index
  0) has a private key; the factory default, the default key in any form, an empty or one-byte key are public.
  Topics 3, 4 and 5 say the same and never suggest a public primary with a private second channel. Facts about the
  radio link come from `docs/comms-rulings.md` and the "What's in v7.11" list, not restated differently.
- **Not yet tried.** Topics 4, 5 and 6 carry, near the top, the line "These steps come from Meshtastic's own
  guides and have not yet been tried on the group's radios." and `asOf` naming the firmware and app versions the
  writer checked against. Every Meshtastic topic carries `asOf`.
- **One rule, one owner:** check-in practice (2), node list reset (5), range figures (6), licence rules and the
  emergency exception (8), frequencies (9), EMP (14). Others link or quote word for word.
- **Checked topics are not reworded:** `surv-signal-for-rescue`, `surv-fallout-get-ready` (radio to keep),
  `surv-winter-storms`, generator and carbon monoxide topics, `surv-store-fuel`. A link block may be added to
  `surv-signal-for-rescue` and `surv-fallout-get-ready` (and their tests adjusted to allow exactly that).
- **Federal rules** are stated as applying in normal times, from FCC pages opened, with the page named.
- **Standing rules:** no 911 or dial button; never the home town; no internal wording in user-visible text; no
  channel keys in the repo; nothing for use against people.

## 8. Diagrams

Drawn after the text is checked and from it, reviewed by someone who looks at the image first; one not
recognisable without its caption is not shipped. Candidates: `comms-line-of-sight` (a hill or tower relay
between two radios, earth curve/obstacle) and `comms-pace` only if it reads without its caption. No diagram of
hand signals unless a source's figure can be followed exactly.

## 9. Batches and sources

- **Task 1 (code):** category lead, search pack, tests.
- **A, Meshtastic core, first:** topics 3, 4, 5, 6, 7.
- **B, other radios:** 8, 9, 10, 12. **C, plan, signals, hardening:** 1, 2, 11, 13, 14, 15. B and C after A.
- **Tool:** the comms card, beside the batches.
- Then diagrams, home/links/search, whole-pack read, whole-branch review with a drive at 360x640, release.

**Sources.** Meshtastic: meshtastic.org documentation (getting started, configuration: LoRa, channels, device
roles, position, power; the Android and Apple app pages; encryption page; range test and antenna pages), current
firmware and app release notes for the "As of" line. Radio services and rules: FCC pages (FRS, GMRS, MURS, CB,
Amateur, Part 97 emergency provision, scanner rules), eCFR for Parts 95 and 97. News: NOAA/NWS (Weather Radio,
SAME), FEMA (IPAWS, EAS, WEA), Ready.gov, CISA. Signals and procedure: Ready.gov, US Army field manuals and ATPs
named with their year (visual signals, radio procedure, phonetic alphabet), ARRL for amateur practice. EMP: CISA,
DHS, FEMA nuclear detonation planning guidance, Ready.gov, EMP Commission reports (with their year). Phones: FCC,
FEMA, Ready.gov, CISA. Web research uses built-in search and fetch only; fetch only URLs a search returned; each
fetched page is confirmed; nothing is written from memory when a page fails.

**Search.** New pages index after all older pages (a `comms` entry in `PACKS`). Keywords follow rule 13. The 123
pinned first-fives are compared with the pre-content build; a change is fixed or ruled, never left.

## 10. Calls made without asking (Jordan can overrule)

1. Category `comms` ("Comms", already defined) holds all fifteen topics; `surv-signal-for-rescue` stays in Basics.
2. Topic ids and titles as in section 4.
3. Topics 4, 5, 6 ship with the "not yet tried" line rather than being held until radios arrive (Jordan kept them
   knowing no radios have arrived). Cost if wrong: a menu path that has moved; the line tells the reader.
4. The comms card is in backups (it holds no key) and warns, not blocks, on key-like text. Cost: a key typed
   anyway would travel in a backup file.
5. Licence and frequency facts are federal and stated once, in topics 8 and 9.
6. No checklist this pack (Jordan's list had none); a comms kit checklist is deferred.

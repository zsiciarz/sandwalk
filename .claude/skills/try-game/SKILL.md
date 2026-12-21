---
name: try-game
description: Play-test the Dune browser games (sandwalk/index.html, callmaker/index.html) in headless Firefox with Playwright. Takes screenshots, runs scripted walks (a metronome walk that must get eaten, an irregular walk that must win), plays Call the Maker end to end with in-page bots (summon, hooks, ride), checks the rhythm detector and measures sound levels. Use after any change to a game page, to reproduce a gameplay or sound bug, to check balance or difficulty, or whenever asked to run, test, try, screenshot or "check it still works", even if the request doesn't mention a browser.
---

# Play-test a game in headless Firefox

The games have no test suite and no build step. This skill drives the real page in
headless Firefox through Python Playwright and reports what happened. Run everything from
the repository root. `SCRATCH` below is the session's scratchpad directory; put
screenshots and throwaway scripts there, not in the repo.

## 1. Smoke test

```sh
uvx --with playwright==1.64.0 python .claude/skills/try-game/scripts/smoke.py SCRATCH/shots
```

It prints `PASS`/`FAIL` for each check, then any browser errors (or `no browser errors`), then
the full paths of the screenshots. It exits 1 if anything failed.

| Scenario | What it checks | Expected |
|---|---|---|
| `title` | Screenshot of the title screen | — |
| `rhythm` | `rhythmOf()` on steady, short-long, stop-and-go and random step times | first three ≥ 0.7–0.9, random ≤ 0.35 |
| `steady` | Steps right every 350 ms on level 1 | a worm hunts and kills the player (~26 steps) |
| `cross` | Irregular steps (150–900 ms, seeded) that go around drum sand | level 1 won, worm interest stays below the hunt threshold of 30 |
| `level` | Screenshot mid-crossing on `--level N` (default 4) | — |

`cross` takes about a minute because the game runs in real time, so the default run skips
it. Add it with `--only title,rhythm,steady,cross,level` after any change to balance,
terrain, water or the worm. `--page PATH` points the script at another copy of the page.

**Read the PNGs.** A screen can be wrong without any error. Things that have gone wrong
before:
- HUD labels overlapping their gauges, because fonts are wider in Firefox than in Chromium
- terrain looking like piles of circles instead of smooth shapes

## 1b. Call the Maker smoke test

```sh
uvx --with playwright==1.64.0 python .claude/skills/try-game/scripts/maker_smoke.py SCRATCH/shots
```

The bots run inside the page (`setInterval`), not through Playwright key presses, because a
strike or a hook is judged within tens of milliseconds. Same output format as `smoke.py`.

| Scenario | What it checks | Expected |
|---|---|---|
| `title` | Screenshot of the title (a surfaced worm idles behind it) | — |
| `ride` | Strikes on every pulse, hooks as the rim arrives, autopilot steers round rock | ancient or great maker, hooks perfect, level won |
| `young` | Smallest worm (no call), hooked and steered the same way | level still won: a weak call costs points, not the level |
| `early` | Hooks set as soon as the worm surfaces | `fell` |
| `late` | Hooks never set | `swallowed` |
| `sloppy` | Strikes up to 130 ms off the pulse (not in the default run) | a worm still comes, smaller than an ancient maker |

`ride` and `young` play in real time (about a minute each). Add `--level N` to check a
later level's balance. `early` and `late` skip the slow part of the summon by placing a
hungry worm nearby. The page's hook is `window.__callmaker` (`game`, `LV`, `player`, `worm`,
`thumper`, `strike`, `setHooks`, `preciseTime`, `beatTime`, `botHooks`, `startLevel`, …), and
`open_page(..., hook="__callmaker")` waits for it.

## 2. Sound levels

You can't listen to the audio, so measure it. The script renders each effect offline and
prints its peak sample and the RMS of its loudest 50 ms window:

```sh
uvx --with playwright==1.64.0 python .claude/skills/try-game/scripts/audio_levels.py
```

It measures Sandwalk's page. Call the Maker shares those sounds and adds `tick`, `hookSet`,
`pull`, `crash` and the riding `rush` layer (`Sound.setRumble(v, rush)`); measure them with a
throwaway script built on the same `RENDER_JS` approach. It flags clipping (peak ≥ 0.99) and footsteps that don't stand out from the ambient bed
(loudness ratio < 2). Footstep numbers vary a little between runs because the sand grains
are random. Levels when the mix was last balanced (loudest-50 ms RMS):

| ambient | step | step-loud | boom | thump | rumble (worm next to you) | roar |
|---|---|---|---|---|---|---|
| 0.004 | 0.02 | 0.03 | 0.22 | 0.13 | 0.18 | 0.38 |

Keep this order: ambient well under footsteps, rumble under the drum-sand boom, and the
worm's roar as the loudest sound. A rumble that's too loud masks footsteps exactly when the
player needs them. Sounds that resemble ocean waves (smooth noise that swells and fades)
break the desert mood, so judge new sounds against the audio design rule in `AGENTS.md` too.
Report the numbers and ask the user to listen; numbers don't capture character.

## 3. Anything else: a throwaway script

For a scenario the scripts don't cover (a specific bug, a thumper decoy, a later level),
write a script in `SCRATCH` that reuses the helpers in `scripts/game.py`:

```python
import sys
sys.path.insert(0, "/abs/path/to/repo/.claude/skills/try-game/scripts")
from game import open_page, start, state, playing, AVOID_DRUM_JS

with open_page() as (page, errors):
    start(page, level=2)                 # skips title/intro, resets score
    page.keyboard.press("ArrowRight")    # one press = one step; holding does nothing
    page.wait_for_timeout(400)           # the game runs in real time
    print(state(page), errors)           # state: level, x, water, rhythm, worms' interest/distance
```

Run it with the same `uvx --with playwright==1.64.0 python` prefix. The page exposes
`window.__sandwalk` (`game`, `LV`, `player`, `worms`, `rhythmOf`, `tryStep`,
`plantThumper`, `advance`). Top-level bindings such as `Sound` and `startLevel` can also be
called from `page.evaluate`.

Pitfalls these scripts already avoid:
- **Don't reload the page between scenarios.** Firefox logs an `InvalidStateError` for every
  sound still scheduled. Call `start()`, which resets the level through `startLevel`.
- **Pause the game loop's audio updates when rendering offline.** The frame loop calls
  `Sound.setRumble()` every frame, and while `Sound.ctx` is an `OfflineAudioContext` it
  schedules changes into the render. That produced random spikes and undid manual gain
  settings. `audio_levels.py` replaces `setRumble` with a no-op during each render.

A new game page needs its own `window.__<game>` test hook and its own scenarios. Copy
`smoke.py` as a starting point.

## Browser version

Playwright is pinned to 1.64.0 so every machine runs the same Firefox build. Playwright
keeps its browsers outside the Python package, so a new machine needs that build installed
once:

```sh
uvx playwright@1.64.0 install firefox
```

If the launch fails because the browser is missing, run that command, after telling the
user, since it downloads a whole browser. Don't change the pinned version to get around it:
a different version expects a different Firefox build.

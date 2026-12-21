# AGENTS.md

This file provides guidance to coding agents working with code in this repository.

## What this is

Browser games inspired by the Dune books. `IDEAS.md` lists five game concepts. Two are built:

- **Sandwalk** (`sandwalk/index.html`): a stealth crossing where rhythmic footsteps attract a sandworm.
- **Call the Maker** (`callmaker/index.html`, prototype): strike a thumper on the pulse to call a worm, hook it, ride it.

Mode #2 in `IDEAS.md` is meant to reuse Sandwalk's rhythm detector, vibration/worm model and thumper.

Keep the content inspired by the books with original names and art. Don't use names, logos or art from the films or from existing Dune games.

## Running and testing

- No build step, dependencies or package manager. Each game is one self-contained HTML file (inline CSS and JS, all audio synthesized with Web Audio). Open it directly in a browser.
- The site is served by GitHub Pages from the repo root. The root `index.html` is a menu that links to each game; add a card there for every new game.
- Shared code is copied, not imported, because each page is self-contained. `callmaker/index.html` copies `rhythmOf`, the terrain generator and renderer, the `Sound` palette and the maw drawing from Sandwalk. A fix to one of these probably belongs in both pages.
- There is no test suite. Verify changes with the `try-game` skill (`.claude/skills/try-game/`; agents without skill support can follow its `SKILL.md` directly): it plays the page in headless Firefox through Playwright (pinned to 1.64.0; install its browser once with `uvx playwright@1.64.0 install firefox`), checks gameplay, takes screenshots and measures sound levels. Quick check: `uvx --with playwright==1.64.0 python .claude/skills/try-game/scripts/smoke.py <scratchpad>/shots`.
- `window.__sandwalk` and `window.__callmaker` are the pages' test hooks. Keep them in step with the skill's scripts when renaming game internals. Call the Maker's check: `uvx --with playwright==1.64.0 python .claude/skills/try-game/scripts/maker_smoke.py <scratchpad>/shots` (about three minutes, since the bots play in real time).

## Sandwalk architecture (`sandwalk/index.html`)

Sections are marked with `// ----` banner comments. How gameplay flows across them:

- **The noise → worm pipeline is the core mechanic.**
  - `tryStep` computes a step's loudness from terrain noise, `rhythmOf(player.times)` and a running bonus, then calls `vibrate(x, y, loud)`. Thumper beats go through the same `vibrate` call.
  - `vibrate` adds distance-attenuated interest to every worm (`HEAR_RANGE`, `LV.sens`) and may retarget it to the loudest recent source.
  - `updateWorm` hunts when `interest > HUNT` and a target exists, roams otherwise, steers around rock, and kills the player on contact. A worm that reaches a thumper target swallows it instead.
  - Balance lives in the constants at the top, the loudness formula in `tryStep`, the decay rates in `updateWorm`, and the per-level settings in `buildLevel`.
- **`rhythmOf`** returns 0–1. It looks at how much the last six step intervals vary (lag 1) and at repeating patterns over lags 2 and 3, so alternating or stop-and-go patterns still count as rhythm.
- **Terrain is a `Uint8Array` grid** (`CELL` = 30 px, `ROWS` = 18; types `SOFT`/`PACKED`/`DRUM`/`SPICE`/`ROCK`, properties in `TER`). `cellAt` treats out-of-bounds as `ROCK`, which also blocks worms.
  - `buildLevel(n)` is seeded (`1000 + n*7919`), so retrying a level gives the same map.
  - The water drain rate comes from the crossing length, so longer levels don't simply run out of water.
- **Rendering:** `renderTerrain` pre-renders the whole level once into an offscreen canvas. Each region is blurred and its alpha re-thresholded, so blobs look organic instead of like piles of circles.
  - Spice is on a separate canvas (`LV.spice`), so a collected cell is erased with `destination-out`. Its grid cell also becomes `SOFT`.
  - Each frame blits the camera slice, then draws world entities, then the screen-space HUD.
- **States:** `game.state` is one of `title` / `intro` / `play` / `paused` / `dying` / `dead` / `won`. HTML overlay screens come from `showOverlay()` and move on via `advance()`. Logic only runs in `play` and `dying`; effects animate in every state.
- **Audio design rule:** avoid smooth noise that swells and fades, because it reads as ocean surf. Build sand from granular crackle buffers (`Sound.grains`), wind from narrow resonant bands whose pitch drifts, and the worm from low beating oscillators plus grain hiss. `setRumble` is called every frame and also drives the wind drift (`wander`).

## Call the Maker architecture (`callmaker/index.html`)

Same layout and banner comments as Sandwalk. `game.state` uses the same values, and while it is `play`, `game.phase` is `summon` / `mount` / `ride`. There is one worm (`worm`) and one thumper.

- **Summon.** Pulses are at `beatTime(k) = game.beat0 + k * LV.period`, in game time. `update` schedules the click (`Sound.tick`) 0.12 s ahead and counts pulses that pass without a strike as misses (`markMiss`).
  - `strike` uses `preciseTime()` (frame time plus time since the frame) and judges the strike against the nearest pulse (`PERFECT` / `GOOD`). Each strike calls `vibrate` with a loudness scaled by `rhythmOf`, and adds to or drains `game.call`.
  - `sizeOf(call)` gives the worm's size (0.7–1.6). Size sets the radius, body length, mount window (`hookWindow`) and ride handling.
  - `updateSummonWorm` is Sandwalk's hunting/roaming logic. Once the hunting worm is within `MOUNT_DIST`, `startMount` runs.
- **Mount.** The worm heads straight for the thumper. `contactTime` is the time until the mouth's rim reaches the player, measured along the worm's heading so it keeps decreasing after the head passes. `setHooks` judges it: too early → `fell`, too late → `swallowed` (also triggered from `updateMount`).
- **Ride.** `hooksNow()` merges held keys, touch and the test override `botHooks`. `updateRide` turns the worm, raises `depth` while no hook is pulled, drains `stamina` (more while pulling), deflects off rock with a stamina cost, collects spice under the head and ends at `LV.width - 8 * CELL`. Per-level tuning (`period`, `tire`, `goad`, `dive`, `drift`) lives in `buildLevel`; `tire` is derived from the ride's length and a `slack` that shrinks with the level, like Sandwalk's water drain. Rock is kept out of the first `CLEAR_COLS` columns, where the summon and the turn-around happen.
- **The worm body.** `moveWorm` records the head's path (each point remembers `emerge`). `sampleBody` walks back along it to place ring segments. `drawWormBody` draws heaped sand, the shadow, the segments (`drawSegment`: ring, crest, scale pits, seam, opened flesh on a pulled side) and the head (`drawHead`: crown plates, closed mouth, or Sandwalk's maw while `gape` > 0). The tail fades into the sand, and sand covers it by `1 - emerge` plus `depth`. `drawWake` draws furrows only where the worm was on the surface. While underground it shows Sandwalk's wormsign, scaled by size.


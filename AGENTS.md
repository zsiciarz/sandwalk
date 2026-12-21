# AGENTS.md

This file provides guidance to coding agents working with code in this repository.

## What this is

Browser games inspired by the Dune books. `IDEAS.md` lists five game concepts. The only one built so far is **Sandwalk** (`sandwalk/index.html`): a stealth crossing where rhythmic footsteps attract a sandworm. The intent is for modes #2 and #3 in `IDEAS.md` to reuse Sandwalk's rhythm detector, vibration/worm model and thumper.

Keep the content inspired by the books with original names and art. Don't use names, logos or art from the films or from existing Dune games.

## Running and testing

- No build step, dependencies or package manager. Each game is one self-contained HTML file (inline CSS and JS, all audio synthesized with Web Audio). Open it directly in a browser.
- The site is served by GitHub Pages from the repo root. The root `index.html` only redirects to `sandwalk/index.html`; turn it into a menu once there is a second game.
- There is no test suite. Verify changes with the `try-game` skill (`.claude/skills/try-game/`; agents without skill support can follow its `SKILL.md` directly): it plays the page in headless Firefox through Playwright (pinned to 1.64.0; install its browser once with `uvx playwright@1.64.0 install firefox`), checks gameplay, takes screenshots and measures sound levels. Quick check: `uvx --with playwright==1.64.0 python .claude/skills/try-game/scripts/smoke.py <scratchpad>/shots`.
- `window.__sandwalk` is the page's test hook. Keep it in step with the skill's scripts when renaming game internals.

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

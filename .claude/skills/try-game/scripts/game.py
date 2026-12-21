"""Shared helpers for driving a game page in headless Firefox.

Import this from smoke.py, audio_levels.py or a throwaway script in the
scratchpad (add this directory to sys.path first).
"""

import contextlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, sync_playwright  # type: ignore[import-not-found]

REPO = Path(__file__).resolve().parents[4]
DEFAULT_PAGE = REPO / "sandwalk" / "index.html"
MAKER_PAGE = REPO / "callmaker" / "index.html"

# Snapshot of the game for assertions and logs.
STATE_JS = """(() => {
  const s = window.__sandwalk, P = s.player;
  return {
    state: s.game.state, cause: s.game.cause, level: s.LV.n, score: s.game.score,
    x: Math.round(P.x), y: Math.round(P.y), width: s.LV.width,
    water: Math.round(P.water), rhythm: +P.rhythm.toFixed(2), spice: P.spice,
    worms: s.worms.map(w => ({ interest: Math.round(w.interest),
      dist: Math.round(Math.hypot(w.x - P.x, w.y - P.y)) })),
  };
})()"""

# Direction for a bot that walks right but steps up around drum sand
# (grid value 2). Only ever steering one way keeps it from oscillating.
AVOID_DRUM_JS = """(() => {
  const s = window.__sandwalk, P = s.player, L = s.LV;
  const c = (x, y) => L.grid[Math.floor(y / 30) * L.cols + Math.floor(x / 30)];
  if (c(P.x + 24, P.y) !== 2 && c(P.x + 48, P.y) !== 2) return 'ArrowRight';
  for (let k = 1; k < 9; k++) if (P.y - 30 * k > 10 && c(P.x + 24, P.y - 30 * k) !== 2) return 'ArrowUp';
  return 'ArrowRight';
})()"""


@contextlib.contextmanager
def open_page(
    page_path: Path = DEFAULT_PAGE, size: tuple[int, int] = (1000, 580), hook: str = "__sandwalk"
) -> Iterator[tuple[Page, list[str]]]:
    """Open the page; yields (page, errors). errors collects page errors and console errors.

    hook is the page's test hook global to wait for: __sandwalk, or __callmaker for Call the Maker.
    """
    errors: list[str] = []
    with sync_playwright() as p:
        browser = p.firefox.launch(firefox_user_prefs={"media.autoplay.default": 0})
        page = browser.new_page(viewport={"width": size[0], "height": size[1]})
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"console: {m.text}") if m.type == "error" else None)
        page.goto(Path(page_path).resolve().as_uri())
        page.wait_for_function(f"window.{hook} !== undefined")
        page.wait_for_timeout(300)
        try:
            yield page, errors
        finally:
            browser.close()


def state(page: Page) -> dict[str, Any]:
    return page.evaluate(STATE_JS)


def start(page: Page, level: int = 1) -> None:
    """Skip the title and intro screens and start walking on the given level."""
    page.keyboard.press("Enter")  # also unlocks audio, like a real first key press
    page.evaluate(f"window.__sandwalk.game.score = 0; startLevel({level}, 'play')")
    page.wait_for_timeout(100)


def playing(page: Page) -> bool:
    return page.evaluate("window.__sandwalk.game.state") == "play"

"""Play-test Call the Maker (callmaker/index.html) in headless Firefox.

Usage: uvx --with playwright==1.64.0 python maker_smoke.py OUT_DIR [--only a,b] [--level N] [--page PATH]

Scenarios (default: all but sloppy):
  title   screenshot of the title screen (a surfaced worm idles behind it)
  ride    the whole arc: a bot strikes on every pulse, sets the hooks as the rim
          arrives and steers around rock. Must call a great or ancient maker,
          hook it and reach the far rocks. Screenshots of every phase.
  young   the smallest worm (no call), hooked and steered by the bots: must
          still reach the far rocks. A balance check: a weak call costs points
          but should not make the level impossible.
  early   hooks set as soon as the worm surfaces: must fall
  late    hooks never set: must be swallowed
  sloppy  strikes up to 130 ms off the pulse: must still call a worm, but a
          smaller one than the perfect caller's ancient maker (about 40 s)
The bots run inside the page (setInterval) so their timing doesn't depend on
Playwright round trips. early and late skip the slow part of the summon by
putting a hungry worm close by. Prints PASS/FAIL per check, any browser
errors and the screenshots' paths. Exits 1 if anything failed.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from game import MAKER_PAGE, open_page  # noqa: E402

STATE_JS = """(() => {
  const s = window.__callmaker, g = s.game, w = s.worm, P = s.player;
  return {
    state: g.state, phase: g.phase, cause: g.cause, level: s.LV.n, score: g.score,
    call: Math.round(g.call), hits: g.hits, hook: g.hook, size: +w.size.toFixed(2), tier: s.tierOf(w.size),
    interest: Math.round(w.interest), dist: Math.round(Math.hypot(w.x - P.x, w.y - P.y)),
    x: Math.round(w.x), width: s.LV.width, stamina: Math.round(w.stamina), depth: Math.round(w.depth),
    spice: g.spice,
  };
})()"""

# Strikes the thumper on every pulse, `jitter` seconds off at most (seeded, uniform).
SUMMON_BOT = """(jitter) => {
  const s = window.__callmaker;
  let seed = 7, k = 0;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  let off = jitter * (2 * rnd() - 1);
  clearInterval(window.__summonBot);
  window.__summonBot = setInterval(() => {
    const g = s.game;
    if (g.state !== 'play' || g.phase !== 'summon') return;
    const t = s.preciseTime();
    while (t > s.beatTime(k) + 0.3) { k++; off = jitter * (2 * rnd() - 1); }
    if (t >= s.beatTime(k) + off) { s.strike(); k++; off = jitter * (2 * rnd() - 1); }
  }, 4);
}"""

# Sets the hooks when the time to contact drops to `at` seconds.
HOOK_BOT = """(at) => {
  const s = window.__callmaker;
  clearInterval(window.__hookBot);
  window.__hookBot = setInterval(() => {
    const g = s.game;
    if (g.state !== 'play' || g.phase !== 'mount' || g.hook || g.mountT < 0.32) return;
    if (g.ttc - (performance.now() - g.frameAt) / 1000 <= at) s.setHooks();
  }, 3);
}"""

# Steers toward the far rocks: picks the heading closest to "east" with no rock
# in a corridor ahead, turns toward it, and pulls both hooks when it starts to dive.
RIDE_BOT = """() => {
  const s = window.__callmaker;
  clearInterval(window.__rideBot);
  window.__rideBot = setInterval(() => {
    const g = s.game, w = s.worm;
    if (g.state !== 'play' || g.phase !== 'ride') { s.botHooks = null; return; }
    const clear = a => {
      const c = Math.cos(a), sn = Math.sin(a);
      for (let d = 20; d <= 240; d += 20)
        for (const lat of [-1.3, 0, 1.3])
          if (s.cellAt(w.x + c * d - sn * lat * w.r, w.y + sn * d + c * lat * w.r) === 4) return false;
      return true;
    };
    let want = w.heading;
    for (const o of [0, 0.2, -0.2, 0.4, -0.4, 0.6, -0.6, 0.8, -0.8, 1.0, -1.0, 1.3, -1.3]) if (clear(o)) { want = o; break; }
    const d = ((want - w.heading + Math.PI * 3) % (2 * Math.PI)) - Math.PI;
    const l = d < -0.06, r = d > 0.06;
    s.botHooks = { l, r, s: !l && !r && w.depth > 25 };
  }, 16);
}"""

STOP_BOTS = """(() => {
  for (const b of ['__summonBot', '__hookBot', '__rideBot']) clearInterval(window[b]);
  window.__callmaker.botHooks = null;
})()"""

# Skip the slow part of the summon: a hungry worm just beyond mounting distance.
NEAR_WORM = """((call) => {
  const s = window.__callmaker, w = s.worm, th = s.thumper;
  w.x = th.x + 420; w.y = th.y; w.heading = Math.PI; w.interest = 80; w.target = { x: th.x, y: th.y };
  s.game.call = call; w.size = s.sizeOf(call);
})"""

ALL = ["title", "ride", "young", "early", "late", "sloppy"]
parser = argparse.ArgumentParser()
parser.add_argument("out_dir", type=Path)
parser.add_argument("--only", default=",".join(s for s in ALL if s != "sloppy"))
parser.add_argument("--level", type=int, default=1)
parser.add_argument("--page", type=Path, default=MAKER_PAGE)
args = parser.parse_args()
wanted = args.only.split(",")
unknown = set(wanted) - set(ALL)
if unknown:
    sys.exit(f"unknown scenario(s): {', '.join(sorted(unknown))}; choose from {', '.join(ALL)}")
args.out_dir.mkdir(parents=True, exist_ok=True)

failures = 0
shots: list[Path] = []


def check(name: str, ok: bool, detail: str) -> None:
    global failures
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")


def shot(page, name: str) -> None:
    path = args.out_dir / f"maker-{name}.png"
    page.screenshot(path=path)
    shots.append(path)


def state(page) -> dict:
    return page.evaluate(STATE_JS)


def start(page, level: int) -> None:
    page.evaluate(STOP_BOTS)
    page.keyboard.press("Enter")  # also unlocks audio, like a real first key press
    page.evaluate(f"window.__callmaker.game.score = 0; window.__callmaker.startLevel({level}, 'play')")
    page.wait_for_timeout(100)


def wait_for(page, pred, timeout: float, every: float = 0.25, on_tick=None) -> dict:
    end = time.monotonic() + timeout
    s = state(page)
    while not pred(s) and time.monotonic() < end:
        page.wait_for_timeout(int(every * 1000))
        s = state(page)
        if on_tick:
            on_tick(s)
    return s


def summon(page, jitter: float, timeout: float = 60) -> dict:
    """Run the summon bot until the worm surfaces; returns the state at that moment."""
    page.evaluate(SUMMON_BOT, jitter)
    taken = {"call": False}

    def tick(s):
        if not taken["call"] and s["interest"] > 30 and s["phase"] == "summon":
            shot(page, "summon")
            taken["call"] = True

    s = wait_for(page, lambda s: s["phase"] != "summon" or s["state"] != "play", timeout, on_tick=tick)
    page.evaluate("clearInterval(window.__summonBot)")
    return s


def ride(page, name: str, shots_on: bool) -> None:
    """Hook on time, then let the autopilot steer to the end; checks the level is won."""
    s = wait_for(page, lambda s: s["phase"] == "ride" or s["state"] != "play", 15)
    check(f"{name}: hooks on time", s["phase"] == "ride" and s["hook"] in ("perfect", "good"),
          f"phase={s['phase']}, hook={s['hook']}, state={s['state']}, cause={s['cause']}")
    page.evaluate(RIDE_BOT)
    page.wait_for_timeout(4000)
    if shots_on:
        shot(page, "ride")
    peak = {"depth": 0}

    def ride_tick(s):
        peak["depth"] = max(peak["depth"], s["depth"])

    s = wait_for(page, lambda s: s["state"] != "play", 120, on_tick=ride_tick)
    if shots_on:
        shot(page, "ride-end")
    check(f"{name}: ride to the far rocks", s["state"] == "won",
          f"{s['tier']}, state={s['state']}, cause={s['cause']}, x={s['x']}/{s['width']}, stamina={s['stamina']}, "
          f"peak dive={peak['depth']}, spice={s['spice']}, score={s['score']}")
    page.evaluate(STOP_BOTS)


with open_page(args.page, hook="__callmaker") as (page, errors):
    if "title" in wanted:
        page.wait_for_timeout(1500)
        shot(page, "title")

    if "ride" in wanted:
        start(page, args.level)
        page.evaluate(HOOK_BOT, 0.01)
        s = summon(page, 0)
        check("perfect call", s["phase"] == "mount" and s["size"] >= 1.2,
              f"phase={s['phase']}, call={s['call']}, size={s['size']} ({s['tier']}), hits={s['hits']}")
        page.wait_for_timeout(500)
        if state(page)["phase"] == "mount":
            shot(page, "mount")
        ride(page, "perfect", True)

    if "young" in wanted:
        start(page, args.level)
        page.evaluate(NEAR_WORM, 0)
        page.evaluate(HOOK_BOT, 0.01)
        ride(page, "young", False)

    if "early" in wanted:
        start(page, args.level)
        page.evaluate(NEAR_WORM, 60)
        page.evaluate(HOOK_BOT, 0.6)
        s = wait_for(page, lambda s: s["state"] != "play", 15)
        page.wait_for_timeout(900)
        shot(page, "early")
        check("hooks too early", s["cause"] == "fell", f"state={s['state']}, cause={s['cause']}, hook={s['hook']}")
        page.evaluate(STOP_BOTS)

    if "late" in wanted:
        start(page, args.level)
        page.evaluate(NEAR_WORM, 60)
        s = wait_for(page, lambda s: s["state"] != "play", 15)
        page.wait_for_timeout(600)
        shot(page, "late")
        check("no hooks", s["cause"] == "swallowed", f"state={s['state']}, cause={s['cause']}")

    if "sloppy" in wanted:
        start(page, args.level)
        s = summon(page, 0.13, timeout=90)
        check("sloppy call", s["phase"] == "mount" and s["size"] < 1.45,
              f"phase={s['phase']}, call={s['call']}, size={s['size']} ({s['tier']}), hits={s['hits']}")
        page.evaluate(STOP_BOTS)

    page.wait_for_timeout(200)
    for e in errors:
        print(f"ERROR {e}")
    failures += len(errors)
    if not errors:
        print("no browser errors")

print("screenshots:")
for p in shots:
    print(f"  {p.resolve()}")
sys.exit(1 if failures else 0)

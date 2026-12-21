"""Play-test Sandwalk in headless Firefox: screenshots plus behaviour checks.

Usage: uvx --with playwright==1.64.0 python smoke.py OUT_DIR [--only a,b] [--level N] [--page PATH]

Scenarios (default: all but cross, which takes about a minute):
  title   screenshot of the title screen
  rhythm  rhythmOf() on known input patterns
  steady  metronome walk: a worm must hunt and kill the player
  cross   irregular walk around drum sand: level 1 must be won
  level   screenshot mid-crossing on --level N (default 4)
Prints PASS/FAIL per check, the screenshots' paths and any browser errors.
Exits 1 if anything failed.
"""

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from game import AVOID_DRUM_JS, DEFAULT_PAGE, open_page, playing, start, state  # noqa: E402

ALL = ["title", "rhythm", "steady", "cross", "level"]
parser = argparse.ArgumentParser()
parser.add_argument("out_dir", type=Path)
parser.add_argument("--only", default=",".join(s for s in ALL if s != "cross"))
parser.add_argument("--level", type=int, default=4)
parser.add_argument("--page", type=Path, default=DEFAULT_PAGE)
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
    path = args.out_dir / f"{name}.png"
    page.screenshot(path=path)
    shots.append(path)


with open_page(args.page) as (page, errors):
    if "title" in wanted:
        shot(page, "title")

    if "rhythm" in wanted:
        cases = {  # name: (step times in seconds, predicate on score, expectation)
            "steady": ([0, .4, .8, 1.2, 1.6, 2.0, 2.4], lambda r: r >= 0.9, ">= 0.9"),
            "short-long": ([0, .3, .9, 1.2, 1.8, 2.1, 2.7, 3.0], lambda r: r >= 0.7, ">= 0.7"),
            "stop-and-go": ([0, .3, .6, 2.0, 2.3, 2.6, 4.0, 4.3, 4.6], lambda r: r >= 0.7, ">= 0.7"),
            "random": ([0, .25, .9, 1.05, 1.7, 2.5, 2.65, 3.3], lambda r: r <= 0.35, "<= 0.35"),
        }
        for name, (times, ok, want) in cases.items():
            r = page.evaluate(f"window.__sandwalk.rhythmOf({times})")
            check(f"rhythm {name}", ok(r), f"{r:.2f} (want {want})")

    if "steady" in wanted:
        start(page, 1)
        hunted = False
        for i in range(60):
            page.keyboard.press("ArrowRight")
            page.wait_for_timeout(350)
            hunted = hunted or max(w["interest"] for w in state(page)["worms"]) > 30
            if i == 12:
                shot(page, "steady-hunting")
            if not playing(page):
                break
        page.wait_for_timeout(600)
        shot(page, "steady-death")
        s = state(page)
        check("steady walk", hunted and s["cause"] == "worm",
              f"hunted={hunted}, state={s['state']}, cause={s['cause']}, after {i + 1} steps")

    if "cross" in wanted:
        start(page, 1)
        rnd = random.Random(7)
        steps, peak = 0, 0
        while playing(page) and steps < 400:
            page.keyboard.press(page.evaluate(AVOID_DRUM_JS))
            steps += 1
            page.wait_for_timeout(int(rnd.uniform(150, 900)))
            peak = max(peak, max(w["interest"] for w in state(page)["worms"]))
        shot(page, "cross-end")
        s = state(page)
        check("irregular crossing", s["state"] == "won",
              f"state={s['state']}, cause={s['cause']}, steps={steps}, water left={s['water']}%, "
              f"peak worm interest={peak} (hunts above 30), x={s['x']}/{s['width']}")

    if "level" in wanted:
        start(page, args.level)
        page.evaluate("(() => { const P = window.__sandwalk.player; P.x = 1500; P.y = 270; })()")
        page.wait_for_timeout(700)
        shot(page, f"level{args.level}")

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

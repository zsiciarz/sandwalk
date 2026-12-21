"""Render each Sandwalk sound offline and print its peak and RMS level.

Usage: uvx --with playwright==1.64.0 python audio_levels.py [--page PATH]

Every effect is rendered over 3 s on top of the always-on ambient bed (wind,
drifting sand), so compare each line against `ambient`. `rumble` is a worm
hunting right next to the player (full threat). Prints the peak sample and the
RMS of the loudest 50 ms window. Flags clipping, and footsteps that don't stand
out from the ambient bed.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from game import DEFAULT_PAGE, open_page  # noqa: E402

# Swap AudioContext for an OfflineAudioContext while Sound.init() builds its
# graph, trigger one effect, render, measure. The game loop calls
# Sound.setRumble() every frame; while Sound.ctx is the offline context that
# would schedule automation into the render and add random spikes, so it is
# paused for the measurement.
RENDER_JS = """async (what) => {
  const effects = {
    ambient() {}, step() { Sound.step(0, 2); }, 'step-loud'() { Sound.step(0, 20); },
    'step-rock'() { Sound.step(4, 0); }, boom() { Sound.boom(); }, thump() { Sound.thump(1); },
    spice() { Sound.spice(); }, chime() { Sound.chime(); },
    rumble() { fullThreat(); }, roar() { Sound.roar(1); },
  };
  function fullThreat() { setRumble.call(Sound, 1.1); } // the game's maximum: threat 1 * 1.1
  const setRumble = Sound.setRumble, orig = window.AudioContext;
  const sr = 44100, oc = new OfflineAudioContext(1, sr * 3, sr);
  Sound.setRumble = () => {};
  Sound.ctx = null;
  window.AudioContext = function () { return oc; };
  try {
    Sound.init();
    window.AudioContext = orig;
    effects[what]();
    const d = (await oc.startRendering()).getChannelData(0);
    // peak sample, and RMS of the loudest 50 ms window (closer to perceived loudness)
    const win = 2200, hop = 1100;
    let peak = 0, loud = 0;
    for (let i = 0; i + win <= d.length; i += hop) {
      let ss = 0;
      for (let j = i; j < i + win; j++) { ss += d[j] * d[j]; peak = Math.max(peak, Math.abs(d[j])); }
      loud = Math.max(loud, Math.sqrt(ss / win));
    }
    return [peak, loud];
  } finally {
    window.AudioContext = orig;
    Sound.ctx = null;
    Sound.setRumble = setRumble;
  }
}"""

EFFECTS = ["ambient", "step", "step-loud", "step-rock", "boom", "thump", "spice", "chime", "rumble", "roar"]

parser = argparse.ArgumentParser()
parser.add_argument("--page", type=Path, default=DEFAULT_PAGE)
args = parser.parse_args()

problems = 0
with open_page(args.page) as (page, errors):
    levels = {e: page.evaluate(RENDER_JS, e) for e in EFFECTS}
    for e in errors:
        print(f"ERROR {e}")
    problems += len(errors)

print(f"{'effect':<10} {'peak':>6} {'loudest 50ms rms':>17}")
for name, (peak, loud) in levels.items():
    note = "  CLIPS" if peak >= 0.99 else ""
    problems += bool(note)
    print(f"{name:<10} {peak:6.3f} {loud:17.4f}{note}")
ratio = levels["step"][1] / levels["ambient"][1]
quiet = ratio < 2
problems += quiet
print(f"step/ambient loudness ratio {ratio:.1f}{'  FOOTSTEPS TOO QUIET (want >= 2)' if quiet else ''}")
sys.exit(1 if problems else 0)

# Dune-inspired browser game ideas

Most of these ideas rely on one piece of code that measures how rhythmic the
player's input is. It keeps the times between the last few key presses and
computes how much they vary (standard deviation divided by the mean). If the
gaps are nearly equal, the steps are rhythmic and the worm notices. To catch
players who repeat a pattern like short-long-short-long, it also compares the
gaps with shifted copies of themselves (lags 2 and 3), so a repeated pattern
counts as a rhythm too. The Web Audio API gives sound, and a canvas draws the
game. No libraries are needed.

---

## Status

| # | Idea | State |
|---|---|---|
| 1 | Sandwalk | **Built and playable** at <https://zsiciarz.github.io/sandwalk/> (source in `sandwalk/`) |
| 2 | Fear Is the Mind-Killer | Not started; reuses Sandwalk's core |
| 3 | Call the Maker | **Prototype playable** at <https://zsiciarz.github.io/sandwalk/callmaker/> (source in `callmaker/`) |
| 4 | Harvester Spotter | Not started |
| 5 | Worm vs. Walker | Not started |

---

## 1. Sandwalk (stealth crossing) — built, see `sandwalk/`

**The core idea:** Cross open desert from one rock outcrop to the next before a
worm reaches you.

- Each key press is one step. Rhythmic steps are loud; irregular steps are
  quiet. A worm's **attention** grows with what it hears and fades over time.
- When a worm is hunting, **wormsign** appears: a moving ridge in the sand
  heading toward you. When it reaches you, it surfaces.
- Terrain changes the rules:
  - **Packed sand** is quieter and a little faster.
  - **Drum sand** booms loudly at any pace.
  - **Spice patches** slow you down but score points.
  - **Rock** is safe: worms can't cross it.
- **Thumpers** are a limited item. Plant one to pull the worm away.
- **Water** (stillsuit reserve) works as a timer, so you can't just tiptoe
  forever.
- **Why it's fun:** Nobody is good at being random. The game turns that into
  the challenge.

**What the built game adds to this plan:**

- Endless numbered levels, generated from a fixed seed per level (a retry
  gives the same map). Each level is longer, with more drum sand, more worms
  (one, then two, then three) and less spare water.
- Running (steps less than 0.2 s apart) is louder.
- A worm that reaches a thumper swallows it.
- HUD: water, thumpers, spice and score, a wormsign bar with the hunt
  threshold marked, a seismograph of the last 5 s of steps, a rhythm meter,
  a crossing minimap, and arrows pointing to hunting worms off screen.
- Touch controls (tap where to step, on-screen thumper button), pause, mute
  and level restart. The best score and furthest level are saved in the
  browser.
- All sound is synthesized: granular sand and footsteps, drifting wind,
  the drum-sand boom, the thumper and the worm's rumble and roar.

## 2. Fear Is the Mind-Killer (psychological twist on #1)

Same stealth crossing, but the **audio works against you**. A heartbeat and a
drone pulse with a steady beat, and people tend to fall into step with what
they hear. As the worm gets closer, the heartbeat speeds up and the pull gets
stronger. Holding a key to **calm your mind** silences the beat, but you can't
move while doing it. Short, a bit evil, and easy to build on top of #1.

## 3. Call the Maker (rhythm game, then riding) — prototype, see `callmaker/`

The opposite of #1: here you *want* the worm to come.

1. **Summon:** Plant a thumper and keep its beat going, timing presses to the
   pulse like a rhythm game. The longer and more accurate your rhythm, the
   **bigger the worm**: more points, more danger.
2. **Mount:** As the worm passes, there's a narrow window to place the **maker
   hooks**. Too early and you fall. Too late and you're swallowed.
3. **Ride:** Pull the hooks left or right to steer, opening the worm's segments
   so it stays on the surface. Keep it heading for a destination before it
   tires or dives.

Three short phases give a full arc, and the score from phase 1 changes how
hard phase 3 is.

**How the prototype plays it:**

- **Summon:** the thumper's spring clicks a pulse (louder on the first of every
  four), a ring closes on the thumper and a pulse track scrolls at the bottom.
  Each Space press is a strike, judged perfect / good / off the pulse.
  `rhythmOf` over the strike times multiplies both how loud the strike is to
  the worm and how much it adds to a CALL meter. Missed pulses drain it. CALL
  sets the worm's size: young maker, maker, great maker or ancient maker.
- **Mount:** the worm surfaces with its mouth open and a ring closes on you.
  The hook window narrows as the worm gets bigger.
- **Ride:** ← / → pull one hook (turns it, and opens the seams on that side),
  ↑ pulls both (straight and faster). With no hook pulled it dives; any pulled
  hook tires it. Rock can't be crossed, and hitting it costs stamina. Bigger
  worms are faster and tire more slowly, but they turn wider and dive sooner.
  Spice the head passes over scores.

## 4. Harvester Spotter (management / defense)

You watch over a spice-harvesting crew. Harvesters make a constant rhythmic
noise, so they always draw worms. You scan the dunes for wormsign, **plant
thumpers as decoys** to buy time, and call the carrier aircraft to airlift each
harvester before the worm arrives. Pulling out early is safe but loses spice.
Waiting earns more but you risk the whole crew. Plays like a tower-defense
game, with the rhythm code reused for the AI.

## 5. Worm vs. Walker (two players, one keyboard)

One player crosses the desert using the step controls from #1. The other is
the **worm**, sees only a "seismic" view of vibrations, and must guess where
the walker is. The walker can plant decoy thumpers or deliberately walk in
rhythm to bluff. Good local multiplayer, and the shared code is still the same
rhythm detector.

---

## Next steps

**#1 Sandwalk** is done and **#3 Call the Maker** has a playable prototype.
#3 copies Sandwalk's rhythm detector (`rhythmOf`), worm hearing (`vibrate`),
hunting movement, terrain and sound palette, and adds a detailed segmented
worm body that later games can reuse. **#2** is the smallest step from here:
the same crossing as #1 with a new audio layer and a "calm" key. Next for #3:
playtest the hook window and ride balance with people, and decide whether
more than one worm should answer a long call.

The games are public, so keep to mechanics and themes inspired by the books,
with original names and art. Avoid names, logos and art from the films or the
existing Dune games.

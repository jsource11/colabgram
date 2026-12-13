# box engine

Particles in a container: the states of matter (a solid vibrating on its lattice, a liquid
flowing at the bottom, a gas flying everywhere) with the heating changes between them, and
entropy (particles released from one half spread through the box while the microstates of
the current macrostate and S = k_B ln Ω are counted). Layout is automatic (no screen
coordinates): the container, its labels and its readouts are fitted with their glass card
inside the stage band, in landscape, vertical and square frames. Specs live in
`colabgram/box/spec.py`, render code in `colabgram/box/handlers.py` (it reuses the motion
engine's card, clock and entrance helpers).

The motion is random but seeded: the same `seed` always gives the same motion, and every
position is a plain number in `spec.py` (tested without rendering). Colors come from the
theme: a solid's particles in `secondary`, a liquid's in `primary`, a gas's in `accent`
(blended while heating), the container and labels in `text`.

## Primitives

### `box_states` (primary: `states`)

| param | default | meaning |
|---|---|---|
| `states` | required | 1 to 3 of `solid`, `liquid`, `gas`, in heating order (each hotter than the one before): `solid`, `[solid, liquid, gas]`, `[liquid, gas]`, `[solid, gas]` ... |
| `particles` | `24` | how many particles (8-40) |
| `seconds` | `3` | seconds each state moves (1-10) |
| `seed` | `0` | another whole number (0-1000000) gives another, repeatable, random motion |
| `thermometer` | `true` | a thermometer beside the container whose level rises with the heat |
| `caption` | none | short line under the container |

A solid's particles sit on a square lattice resting on the floor and only vibrate around
their sites. A liquid's particles stay close together at the bottom, in rows that slide back
and forth past each other while every particle jiggles: the liquid flows but keeps its
volume. A gas's particles fly straight and fast in random directions and bounce off the
walls, filling the whole container. With more than one state, a 2-second heating change
plays between each pair: small flames light under the container, the thermometer rises,
the particles blend from the old motion into the new one (already moving) and change color,
and the name under the container reads the change (`Fusión`, `Vaporización`,
`Sublimación`) before the new state's name (`Sólido`, `Líquido`, `Gas`).

### `box_entropy` (primary: `particles`)

| param | default | meaning |
|---|---|---|
| `particles` | `12` | how many particles (4-30) |
| `seconds` | `8` | seconds they spread after the partition lifts (2-20) |
| `seed` | `0` | another whole number (0-1000000) gives another, repeatable, random motion |
| `chart` | `true` | bars of Ω for every macrostate (0 to N particles on the left), the current one lit |
| `formula` | `true` | live `Ω = C(N, n)` with its value and `S = k_B ln Ω` in units of k_B |
| `caption` | none | short line under the box |

All particles start in the left half, behind a partition. The partition lifts and they fly
in random directions, bouncing off the walls of the whole box; a dashed line marks the
middle. Under each half, a count shows how many particles are there (`izquierda: 9`,
`derecha: 3`): that pair is the macrostate. Each time it changes, the lit bar moves and the
lines are rewritten, e.g. `Ω = C(12, 9) = 220` and `S = k_B ln Ω = 5.39 k_B`; all on one
side gives Ω = 1 and S = 0, the even split the tallest bar and the largest entropy. Large
Ω values are grouped in thousands (`155 117 520`). The chart sits beside the box, under it,
or under it next to the formula, whichever lets the stage show everything biggest.

## Example

```yaml
theme: aurora
scenes:
  - box_states: solid
  - box_states: { states: [solid, liquid, gas], caption: "Al calentar: fusión y vaporización" }
  - box_states: { states: gas, particles: 16, seed: 3, thermometer: false }
  - box_entropy: 4
  - box_entropy: { particles: 20, seconds: 10, caption: "El orden se pierde solo" }
```

## Templates

- `states_of_matter` — `box_states` (`solid`, `liquid`, `gas`, then `[solid, liquid, gas]` heating)
- `entropy` — `box_entropy` (4, 12 and 30 particles), with `equation` for Ω = C(N, n) and S = k_B ln Ω

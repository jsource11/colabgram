# apparatus engine

Lab apparatus drawn as clean diagrams: a light ray reflecting off a flat mirror with the
normal and equal angles, parallel rays converging on the focus of a curved mirror; a lever,
a pulley system and an inclined plane trading force for distance with the same work; a
water loop (pump, flow, narrow section) and the circuit it stands for (battery, current,
resistor). Layout is automatic (no screen coordinates): each diagram is fitted with its
glass card inside the stage band, in landscape, vertical and square frames. Specs live in
`colabgram/apparatus/spec.py`, render code in `colabgram/apparatus/handlers.py`.

Every value the renderer draws is plain Python in the spec (ray points, label positions,
machine geometry, the loop path, Ohm's law and its lines), so it is tested without
rendering. Labels are short (a name or a math symbol) and sit beside the lines, never on
them; the numbers go to a readout line. All math is plain mathtext (no LaTeX needed).
Colors come from the theme: light rays and the effort `accent`, angle arcs, water and the
current arrow `primary`, loads, ramps, the narrow section and the resistor `secondary`,
mirrors, ground and wires `text`.

## Primitives

### `apparatus_reflect` (primary: `angle`)

| param | default | meaning |
|---|---|---|
| `angle` | `40` | angle of incidence in degrees, measured from the normal (15-75) |
| `arcs` | `true` | the angle arcs θi and θr and the line `θi = θr = 40°` under the mirror |
| `normal` | `normal` | name written above the normal line |
| `caption` | none | short line under the diagram |

The mirror is drawn with its hatched back, then the dashed normal. The light pen draws the
incoming ray down to the mirror, a pulse marks the hit and the reflected ray leaves at the
same angle on the other side of the normal. Each angle label sits on its arc's bisector,
far enough out to clear both the ray and the normal.

### `apparatus_focus` (primary: `rays`)

| param | default | meaning |
|---|---|---|
| `rays` | `6` | parallel rays, an even number (2-8): none runs along the axis |
| `caption` | none | short line under the diagram |

A curved (parabolic) mirror; the parallel rays arrive from the left, each reflects by the
law of reflection and all of them meet at the focal point, which lights up with its label
`F` (on the axis, between the innermost rays).

### `apparatus_machine` (primary: `kind`)

| param | default | meaning |
|---|---|---|
| `kind` | required | `lever` (beam on a fulcrum), `pulley` (pulley system), `incline` (inclined plane) |
| `load` | `300` | weight of the load in N (1-10000) |
| `advantage` | `3` | mechanical advantage (1-5): the lever's effort arm over its load arm; for `pulley` the rope strands holding the load, a whole number from 1 to 4; for `incline` the slope's length over its height, above 1 |
| `lift` | `0.5` | how high the load is lifted, in m (0.1-10) |
| `caption` | none | short line under the diagram |

The effort `F` is the load over the advantage and travels the lift times the advantage, so
the work is the same: the readout shows `P · h = 300 N × 0.5 m = 150 J` and
`F · d = 100 N × 1.5 m = 150 J`. The machine moves once: the lever tilts (its effort end
drops `advantage` times as far as the load rises, never to the ground), the pulley's free
end is pulled `advantage` times as far as the load rises (one strand: a single fixed
pulley), the block is pushed up the ramp (its path is `advantage` times its rise). Then the
dimension lines `h` and `d` show both distances. On a wide stage a tall machine (the
pulley) gets its readout beside it, otherwise under it.

### `apparatus_pipe` (primary: `pressure`)

| param | default | meaning |
|---|---|---|
| `pressure` | `[1, 2, 3]` | the pump's pressure level (1-5), or up to 4 levels in turn |
| `labels` | `["V", "I", "R"]` | names of the pump, the flow and the narrow section (3 names, at most 24 characters each) |
| `caption` | none | short line under the diagram |

The water analogy: a pump pushes water round a closed pipe through a narrow section. For
each level the pump's gauge lights that many segments and the drops run round the loop for
a while, faster with more pressure (proportional to it).

### `apparatus_circuit` (primary: `voltage`)

| param | default | meaning |
|---|---|---|
| `voltage` | required | battery voltage in V (0.5-240), or up to 4 voltages in turn |
| `resistance` | `4` | resistance in Ω (0.5-1000) |
| `caption` | none | short line under the diagram |

The same loop as a circuit: battery (long plate +), wires, a resistor, the current arrow
and charges running clockwise from the + terminal. Labels `V = 12 V`, `R = 4 Ω`,
`I = 3 A` and the line `I = V/R = 12 V / 4 Ω = 3 A` (inside the loop when it fits, under
it otherwise). For each voltage the labels change and the charges run faster in proportion
to the current. For the V-I line use the `axes` engine (`curves: ["x/4"]`).

## Example

```yaml
theme: aurora
scenes:
  - apparatus_reflect: { angle: 40, caption: "θi = θr" }
  - apparatus_focus: { rays: 6 }
  - apparatus_machine: { kind: lever, load: 300, advantage: 3, lift: 0.5 }
  - apparatus_machine: { kind: pulley, load: 400, advantage: 4 }
  - apparatus_machine: { kind: incline, advantage: 3, lift: 1 }
  - apparatus_pipe: { pressure: [1, 3], labels: ["Bomba: voltaje", "Caudal: corriente", "Estrechez: resistencia"] }
  - apparatus_circuit: { voltage: [3, 6, 12], resistance: 3 }
  - axes: { curves: ["x/3"], labels: ["R = 3\\ \\Omega"], x_range: [0, 13], y_range: [0, 5], grid: false }
```

## Templates

- `light_reflection` — `apparatus_reflect` (without and with arcs, 40° and 25°), then `apparatus_focus`
- `simple_machines` — `apparatus_machine` (`lever`, `pulley`, `incline`), with `equation` P·h = F·d
- `ohms_law` — `apparatus_pipe`, `apparatus_circuit` (3, 6, 12 V), `equation` V = I·R and `axes` for the V-I lines

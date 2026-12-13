# motion engine

Bodies moving over time with the vectors attached to them: free fall, bodies pushed or
slowed by friction on a track (Newton's laws), runners on a lap or a straight line (speed vs
velocity), collisions with their momentum, projectiles and circular motion with a tangential
release; and synced displays driven by the same clock: energy bars beside a ball on a ramp,
`x(t)`, `v(t)` and phase-space panels beside a mass on a spring, and clocks and rulers at
rest next to moving ones (special relativity). Layout is automatic (no screen coordinates): each primitive is fitted to the stage
with its glass card inside the stage band, in landscape, vertical and square frames, and
every color comes from the theme (velocity `primary`, forces `accent`, friction and
components `secondary`). Specs live in `colabgram/motion/spec.py`, render code in
`colabgram/motion/handlers.py`.

The physics is plain Python in the spec: every primitive has a "state at time t" function in
SI units (metres, seconds, newtons), and the mathtext lines it writes, so values are tested
without rendering. The handler plays the physical time on a clock — real time when it lasts
2.5-6 s, slow motion below, fast forward above — and every frame moves the bodies, re-aims
the vectors (a vanishing vector hides with its name), lights strobe marks whose instant has
passed and rewrites live values. All math is plain mathtext (no LaTeX needed).

## Primitives

### `motion_drop` (primary: `masses`)

| param | default | meaning |
|---|---|---|
| `masses` | required | a mass or up to 4 masses in kg (0.1-1000), dropped side by side; heavier is drawn bigger |
| `labels` | `[]` | one name per mass (at most 16 characters); default `<m> kg` |
| `height` | `5` | drop height in m (1-100) |
| `g` | `9.8` | gravity in m/s² (1-30; the Moon is 1.6) |
| `trace` | `true` | ghosts at equal time steps: always level across the bodies, further apart as the fall speeds up |
| `timer` | `true` | running clock `t = … s` and the value of `g` |
| `caption` | none | short line under the stage |

Every body falls `h − ½ g t²` whatever its mass, so all land together after `√(2h/g)`.

### `motion_track` (primary: `lanes`)

| param | default | meaning |
|---|---|---|
| `lanes` | required | 1-3 lanes, each a mapping (see below) |
| `seconds` | `4` | time simulated, in s (0.5-20) |
| `g` | `9.8` | gravity in m/s² (1-30), for friction `μ·m·g` |
| `vectors` | `true` | velocity `v` (above the body), applied force `F` (front) and friction `f` (back) |
| `trace` | `true` | strobe marks on the track at equal time steps: even gaps = constant speed |
| `readout` | `true` | each lane's law with its numbers, e.g. `a = F/m = 10/2 = 5 m/s²` |
| `caption` | none | short line under the stage |

A lane has `mass` (kg, 0.1-1000, default 1), `v0` (m/s, 0-50), `force` (N, 0-1000, pushes
forward), `friction` (μ, 0-1), `body` (`ball`, `block` or `car`) and `label` (at most 20
characters). The acceleration is `(F − μ·m·g)/m` while the body moves; a body that slows to a
stop stays put (static friction balances a smaller push), and a lane whose push does not beat
its friction never moves. At least one lane must move. A `car` carries a passenger who leans
forward while the car brakes (inertia) and settles once it stops; a `ball` rolls.

### `motion_path` (primary: `paths`)

| param | default | meaning |
|---|---|---|
| `paths` | required | 1-2 runners, each a mapping: `shape` (`circle`: one lap, `line`), `distance` (m, 1-10000, default 400), `label` |
| `seconds` | `60` | time each runner takes, in s (1-3600) |
| `vectors` | `true` | velocity arrow (tangent, constant length) and displacement arrow from the start |
| `readout` | `true` | at the end, speed `= distance / t` and average velocity = displacement / t |
| `caption` | none | short line under the stage |

While they run, `distancia` and `desplazamiento` count live; after a full lap the
displacement is back to 0, on a line it equals the distance.

### `motion_collide` (primary: `kind`)

| param | default | meaning |
|---|---|---|
| `kind` | required | `elastic` (they bounce off) or `inelastic` (they stick together) |
| `masses` | `[1, 1]` | `[m1, m2]` in kg (0.1-100) |
| `velocities` | `[2, 0]` | `[v1, v2]` in m/s (−20 to 20, right is positive); `v1 > v2` so ball 1 reaches ball 2 |
| `vectors` | `true` | momentum arrows `p = m·v` per ball and the total, which never changes |
| `readout` | `true` | total momentum before, then after, with the numbers |
| `caption` | none | short line under the stage |

Head-on collision on a frictionless track; the balls touch after 1.6 s and the fastest ball
never covers more than a fixed run, whatever the speeds.

### `motion_projectile` (primary: `angle`)

| param | default | meaning |
|---|---|---|
| `angle` | `45` | launch angle in degrees (5-85) |
| `speed` | `20` | launch speed in m/s (1-50) |
| `g` | `9.8` | gravity in m/s² (1-30) |
| `components` | `true` | `v_x` (constant) and `v_y` (shrinks, flips) arrows and the body's shadows on both axes |
| `trace` | `true` | strobe marks at equal time steps on the path and on both axes |
| `equations` | `true` | `x(t)`, `y(t)` and the range beside the flight (below it in tall frames) |
| `caption` | none | short line under the stage |

### `motion_orbit` (primary: `radius`)

| param | default | meaning |
|---|---|---|
| `radius` | `1` | string length in m (0.2-10) |
| `speed` | `3` | speed in m/s (0.1-30) |
| `mass` | `0.5` | ball mass in kg (0.1-100) |
| `turns` | `1.5` | turns shown (0.25-3) |
| `release` | `false` | the string breaks after the turns: the force vanishes and the ball flies off along the tangent |
| `vectors` | `true` | velocity (tangent) and centripetal force (towards the centre) |
| `readout` | `true` | `a_c = v²/r` and `F_c = m·a_c` with the numbers |
| `caption` | none | short line under the stage |

### `motion_ramp` (primary: `height`)

| param | default | meaning |
|---|---|---|
| `height` | `5` | ramp height in m (0.5-50) |
| `angle` | `30` | slope in degrees (10-60) |
| `mass` | `2` | ball mass in kg (0.1-100) |
| `g` | `9.8` | gravity in m/s² (1-30) |
| `readout` | `true` | `E_p = m g h` before the roll, then `E_c = ½ m v²` and `v = √(2gh)` with the numbers |
| `caption` | none | short line under the stage |

A ball rolls down a frictionless ramp (`a = g sin θ`) while three synced bars show the
potential energy `m g y` falling, the kinetic energy `½ m v²` growing and their total, which
never changes; live values in joules sit under the bar names (whole joules from 100 J up).
The bottom speed depends on the height only: a gentler slope takes longer, not faster.

### `motion_spring` (primary: `mass`)

| param | default | meaning |
|---|---|---|
| `mass` | `1` | mass in kg (0.1-10) |
| `k` | `4` | spring constant in N/m (0.1-100) |
| `amplitude` | `0.5` | starting stretch in m (0.05-2), released at rest |
| `periods` | `2` | periods shown (0.5-4) |
| `readout` | `true` | `ω = √(k/m)` and `T = 2π/ω` with the numbers |
| `caption` | none | short line under the stage |

A block on a spring oscillates, `x = A cos ωt`, `v = −Aω sin ωt`; one clock draws three
panels at once: position `x(t)`, velocity `v(t)` and phase space (`v` against `x`), where the
point runs round an ellipse (constant energy). Panels sit in a row under the spring in wide
frames and in a 2 + 1 grid in tall ones.

### `motion_relativity` (primary: `speed`)

| param | default | meaning |
|---|---|---|
| `speed` | `0.8` | speed of the moving frame as a fraction of c (0.1-0.99) |
| `effect` | `both` | `time`: two clocks; `length`: two 1 m rulers; `both` |
| `seconds` | `12` | time the clock at rest runs, in s (1-60); a hand turns once every 12 s |
| `readout` | `true` | `γ = 1/√(1 − v²/c²)`, then `Δt' = Δt/γ` and/or `L = L₀/γ` with the numbers |
| `caption` | none | short line under the stage |

Two rows, `en reposo` and `a 0.8c`: the moving row's ruler first contracts to `1/γ` m, then
the row travels right while its clock hand turns `γ` times slower than the one at rest; live
times `t` and `t'` sit beside the clocks. For the γ curve itself use `axes` with
`1/sqrt(1 - x**2)` (see `special_relativity`).

## Extending

A new motion primitive (for instance a display synced with the motion: energy bars, an
`x(t)` plot, a clock) adds its state function to `spec.py` and, in its handler, lays out the
extra panel next to the world before `_card`, then updates it in the same `step(t)` that
`_run_clock` calls for the bodies. `motion_ramp`, `motion_spring` and `motion_relativity`
follow this recipe: bars are redrawn with `_bar` corners, a panel's full curve is laid out
with the panel and its trail grows with `pointwise_become_partial`, and dots are placed from
the panel's origin on screen times the fit scale.

## Example

```yaml
theme: cyber
scenes:
  - motion_drop: { masses: [1, 10], labels: ["pelota", "bola"], caption: "Llegan a la vez" }
  - motion_track:
      lanes:
        - { v0: 3, friction: 0.2, body: ball, label: "con fricción" }
        - { v0: 3, body: ball, label: "sin fricción" }
  - motion_path:
      paths: [{ shape: circle, label: "A" }, { shape: line, label: "B" }]
      seconds: 80
  - motion_collide: { kind: elastic, masses: [1, 1], velocities: [2, 0] }
  - motion_projectile: { angle: 30, speed: 20 }
  - motion_orbit: { radius: 1, speed: 3, release: true }
  - motion_ramp: { height: 5, angle: 30, mass: 2, caption: "La energía total no cambia" }
  - motion_spring: { mass: 1, k: 4, amplitude: 0.5, periods: 2 }
  - motion_relativity: { speed: 0.8, effect: time }
```

## Templates

- `gravity` — `motion_drop`
- `newtons_first_law` — `motion_track` (rolling balls, braking car)
- `newtons_second_law` — `motion_track`
- `speed_vs_velocity` — `motion_path`, `plane_vectors`
- `conservation_of_momentum` — `motion_collide`
- `projectile_motion` — `motion_projectile`
- `circular_motion` — `motion_orbit`
- `work_and_energy` — `motion_ramp`
- `simple_harmonic_oscillator` — `motion_spring`
- `special_relativity` — `motion_relativity`, `axes` (γ against v/c)

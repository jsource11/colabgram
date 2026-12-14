# wave engine

Waves in 2D: a transverse wave travelling along a rope, sound as compressions and
rarefactions of the air, two point sources interfering and Young's double slit. Layout is
automatic (no screen coordinates): each primitive is fitted to the stage with its glass card
inside the stage band, in landscape, vertical and square frames, and every color comes from
the theme. Specs and the values the renderer draws live in `colabgram/wave/spec.py`, render
code in `colabgram/wave/handlers.py`.

Each wave first runs (the rope, the air layers or the crests are redrawn every frame), then
the field dims to a faint background and the labels arrive, so a word never sits on a bright
stroke. Labels and formulas are in Spanish and plain mathtext (no LaTeX needed).

Every parameter is checked before rendering; errors name the scene and the parameter, e.g.
`scene 3 (wave_slits): order 2 lands at y = 3.00, off the screen (|y| <= 2.5); use fewer
orders, a smaller wavelength or a wider separation`.

## Primitives

### `wave` (primary: `wavelength`)

| param | default | meaning |
|---|---|---|
| `wavelength` | `2` | wavelength λ in metres, 1-3, on an 8 m rope |
| `amplitude` | `1` | amplitude A in metres, 0.3-1.5 |
| `frequency` | `2` | frequency f in hertz, 0.5-10 |
| `caption` | none | short line under the stage |

The rope is traced by the light pen over its dashed rest line and the wave travels right for
two periods; a tracked particle only moves up and down (transverse). Then λ is measured
between the first two crests, *cresta* tops the last crest, *valle* the first trough, the
amplitude arrow rises from the rest line to the crest level, and `v = f·λ` is worked out with
the values (`v = 2 Hz · 2 m = 4 m/s`).

### `wave_sound` (primary: `wavelength`)

| param | default | meaning |
|---|---|---|
| `wavelength` | `1.5` | distance between compressions, 0.8-2.5 (speaker to ear is 7) |
| `caption` | none | short line under the stage |

A speaker (*altavoz*) and an ear (*oído*). Air layers are arcs, 8 per wavelength at rest.
The cone vibrates and the front travels to the ear: layers behind the front oscillate about
their rest place (the air does not travel, the pattern does) and bunch into compressions
(bright, thick arcs) and rarefactions (faint, thin arcs); ahead of the front the air is still.
The ear lights up when the front arrives; two periods later one compression (*compresión,
aire denso*) and one rarefaction (*rarefacción, aire disperso*) are highlighted and labelled.

### `wave_sources` (primary: `separation`)

| param | default | meaning |
|---|---|---|
| `separation` | `2` | distance d between the sources S₁ and S₂, 1-4 |
| `wavelength` | `0.8` | wavelength λ, 0.4-1.5; d must be 1 to 5 times λ |
| `caption` | none | short line under the stage |

Two in-phase sources send circular crests (bright) and troughs (faint) across the field. The
field dims, then the constructive lines (path difference r₂ − r₁ = mλ, solid, `accent`) and
the destructive lines ((m + ½)λ, dashed, `muted`) are drawn, with a legend (*constructiva
(brillante)*, *destructiva (oscura)*), and a screen strip on the right shows the bright and
dark bands, cos²(πΔr/λ). Wide stages put the legend beside the field, tall ones under it.

### `wave_slits` (primary: `separation`)

| param | default | meaning |
|---|---|---|
| `separation` | `2` | distance d between the slits, 1-4 |
| `wavelength` | `0.5` | wavelength λ, 0.4-1.5; d at most 6 times λ |
| `orders` | `2` | maxima labelled on each side of the centre, 1-3 |
| `caption` | none | short line under the stage |

A plane wave reaches the barrier with two slits (*rendijas*); each slit sends circular wavelets to the
screen (*pantalla*, 4 away). The waves dim, the screen strip lights up with the pattern
cos²(πd·sinθ/λ) under the envelope of slits d/4 wide (bright bands fade going out) and its
intensity curve is traced; the maxima `m = -orders … orders` are labelled where
d·sinθ = mλ. Then `d` is marked between the slits, the ray to the first maximum shows θ, and
the formulas `d·sinθ = mλ`, `m = 1: sinθ₁ = λ / d` and the value (`sinθ₁ = 0.5 / 2 = 0.25`)
appear. Every order needs m·λ < d and must land on the screen (|y| <= 2.5).

## Example

```yaml
theme: aurora
scenes:
  - wave: { wavelength: 2, amplitude: 1, frequency: 2, caption: "La forma viaja; la cuerda sube y baja" }
  - wave_sound: { wavelength: 1.5, caption: "Compresiones y rarefacciones" }
  - wave_sources: { separation: 2, wavelength: 0.8 }
  - wave_slits: { separation: 2, wavelength: 0.5, orders: 2 }
```

## Templates

- `waves` — `wave` (plus `axes_sweep` for λ and A on a graph)
- `sound_as_waves` — `wave_sound`
- `wave_interference` — `wave_sources`, `wave_slits`

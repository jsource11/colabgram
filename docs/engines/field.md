# field engine

Fields you cannot see, drawn as lines: the electric field of point charges (one charge, a
dipole, any mix of up to 4) with a test charge and the force on it, and bar magnets whose
curved field lines run from N to S while opposite poles attract and like poles repel.
Layout is automatic (no screen coordinates): the field box grows around the charges or
magnets to the stage's shape, and the picture is fitted with its glass card inside the
stage band, in landscape, vertical and square frames. Specs live in
`colabgram/field/spec.py`, render code in `colabgram/field/handlers.py`.

Field lines are traced from the field itself (step by step along its direction) and drawn
by the light pen in that direction, then an arrowhead pops in halfway along each. Colors
come from the theme: lines in `primary`, a positive charge and the N pole in `accent`, a
negative charge and the S pole in `secondary`. Charges, magnets, the test charge and its
force sit above the lines.

## Primitives

### `field_charges` (primary: `charges`)

| param | default | meaning |
|---|---|---|
| `charges` | required | 1 to 4 charges `[x, y, q]`: `x` and `y` between -4 and 4, `q` a whole number from -3 to 3 other than 0; charges at least 1.5 apart. One charge may be written without the outer list: `[0, 0, 1]` |
| `lines` | `8` | field lines per unit charge (4-16) |
| `test` | none | a positive test charge at `[x, y]` (within ±4, at least 1 from every charge, not where the field is zero) |
| `caption` | none | short line under the field |

Lines leave every positive charge, evenly spread (the first one along +x), and end on a
negative charge or at the edge of the box; a negative charge also gets lines arriving from
far away, so a lone negative charge shows lines converging on it. A bigger `|q|` is a bigger
disc with more lines. With `test`, the field line through the test charge lights up in
`accent`, the test charge appears on it and the force arrow `F` grows along the line, in the
field's direction.

### `field_magnets` (primary: `facing`)

| param | default | meaning |
|---|---|---|
| `facing` | required | `single`: one bar magnet; `ns`: the N pole of one faces the S pole of the other (attract); `nn`, `ss`: like poles face each other (repel) |
| `lines` | `12` | field lines leaving each N pole (4-16) |
| `move` | `true` | after the force arrows show, the pair slides together (attract) or apart (repel) and the field is drawn again at the new place |
| `caption` | none | short line under the magnets |

Each bar is half N, half S, lettered. Its field lines leave the N pole, curve around and
reach an S pole (or leave the box), and every S pole also takes lines arriving from the
box edge, so a lone bar's field is the same on both sides. Only the part of a line outside
the bars is drawn, and a piece shorter than 0.5 (such as the gap between touching bars)
is dropped. Facing N and S, the lines jump straight across the gap; facing like poles,
they bend away from each other and meet at the balance point between them. Side by side on wide and square stages,
stacked on tall (vertical) ones. No numbers or formulas are shown.

## Example

```yaml
theme: aurora
scenes:
  - field_charges: [0, 0, 1]
  - field_charges: { charges: [[-2, 0, 1], [2, 0, -1]], lines: 12, caption: "Dipolo: de + a −" }
  - field_charges: { charges: [[-2, 0, 1], [2, 0, -1]], test: [0, 1.5] }
  - field_magnets: single
  - field_magnets: { facing: ns, caption: "Polos opuestos se atraen" }
  - field_magnets: { facing: nn, move: false }
```

## Beyond point sources

`trace(field, start, end=...)` in `colabgram/field/spec.py` follows any field function, not
only point charges and poles; closed B loops and the field around a current (Maxwell's
equations, planned for 0.8.0) are meant to reuse it with their own field and stop rule.

## Templates

- `electric_fields` — `field_charges` (lone +, lone −, dipole, test charge, two equal charges), with `axes` for E = kQ/r²
- `magnets` — `field_magnets` (`single`, `ns`, `nn`, `ss`)

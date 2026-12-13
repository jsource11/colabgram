# bits engine

Bits and the arithmetic built on them: binary numbers as light switches, logic gates with
their truth tables, and RSA's modular arithmetic with small primes. Layout is automatic (no
screen coordinates): each primitive is fitted to the stage with its glass card inside the
stage band, in landscape, vertical and square frames, and every color comes from the theme
(a `1` lights up in `primary`, a `0` dims to `muted`). Specs live in
`colabgram/bits/spec.py`, render code in `colabgram/bits/handlers.py`.

A value that changes (a switch's digit, the place value sum, a wire's 0/1, the RSA chip)
dissolves while its successor materializes and then leaves the scene, so it is never drawn
behind the live one. Switches, bulbs, wires and the table marker stay on stage and only
animate their state.

## Primitives

### `bits` (primary: `values`)

| param | default | meaning |
|---|---|---|
| `values` | required | a number or up to 8 numbers shown one after another, each 0-255, e.g. `[0, 1, 2, 3]` |
| `width` | `4` | switches in the row (1-8); every value must fit (`2^width - 1` at most) |
| `sum` | `true` | the place values of the switches that are on, adding up to the decimal (`4 + 1 = 5`) |
| `caption` | none | short line under the switches |

Each switch shows its place value (8, 4, 2, 1), a bulb and its digit. For every value the
switches that change flip, their bulbs light up or go dark, the lit place values turn
`accent` and the sum updates. A long sum (`128 + 64 + … = 255`) shrinks to the width of
the row.

### `bits_gate` (primary: `gate`)

| param | default | meaning |
|---|---|---|
| `gate` | required | `and`, `or`, `not` or `nand` (drawn as an AND followed by a NOT) |
| `caption` | none | short line under the gate and its table |

The gate symbol is traced by the light pen, with input wires `A` (and `B`) and the output
`Q`. The truth table fills row by row in counting order: a marker moves to the row, the
input wires light up (1) or dim (0) with their value over the wire, then the output wire
(and the NAND middle wire) follows and the `Q` cell appears. Wide stages put the table right
of the gate, tall ones under it.

### `bits_rsa` (primary: `step`)

| param | default | meaning |
|---|---|---|
| `step` | required | `keys`, `encrypt` or `decrypt` |
| `p`, `q` | `3`, `11` | two different primes, 2-97 |
| `e` | `3` | public exponent, `2 <= e < φ(n)` with `gcd(e, φ(n)) = 1` |
| `message` | `7` | the number sent, smaller than `n = p·q` |
| `names` | `["Alice", "Bob"]` | sender and receiver |
| `caption` | none | short line under the stage |

- `keys`: `n = p·q`, `φ(n) = (p − 1)(q − 1)`, `e` with `gcd(e, φ(n)) = 1` and
  `d` with `e·d ≡ 1 (mod φ(n))`, one line at a time, then the public key `(e, n)` and the
  private key `(d, n)` (labelled *clave pública* / *clave privada*).
- `encrypt`: the sender holds `m`; `c = m^e mod n` is worked out by square-and-multiply
  (every product reduced mod n as soon as it appears) and the ciphertext chip travels along
  the arrow to the receiver.
- `decrypt`: the ciphertext travels to the receiver, `m = c^d mod n` is worked out the same
  way and the chip turns into the recovered message.

The exponent a step uses must take at most 6 square-and-multiply lines to fit on screen
(`e = 17` does, `d = 2753` for `p = 61, q = 53` does not: the error says how many lines it
needs). All math is plain mathtext (no LaTeX needed).

## Example

```yaml
theme: cyber
scenes:
  - bits: { values: [0, 1, 2, 3], caption: "Contar en binario" }
  - bits: { values: [5, 255], width: 8 }
  - bits_gate: { gate: nand, caption: "NAND = NOT(AND)" }
  - bits_rsa: keys
  - bits_rsa: { step: encrypt, p: 3, q: 11, e: 3, message: 7 }
  - bits_rsa: decrypt
```

## Templates

- `binary_numbers` — `bits`
- `boolean_logic_gates` — `bits_gate`
- `rsa_encryption` — `bits_rsa`

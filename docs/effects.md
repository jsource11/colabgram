# Visual effects (v0.2)

Six effect primitives built on the colabgram motion language. Each one is a YAML scene and a
`Video` method (`v.counter(to=1250)`), is validated before rendering, and works in every theme
(`aurora`, `synth`, `ink`). Stage changes now use a **light-sweep** transition: a band of light
crosses the outgoing content while it dissolves.

Full example: [`examples/fx_showcase.yaml`](../examples/fx_showcase.yaml).

## `morph`

One equation (or text) liquid-morphs into the next on a glass card.

| Param | Default | Notes |
|---|---|---|
| `steps` | required | 2-6 equations (or texts) that morph one into the next. |
| `mode` | `math` | `math` or `text`. |
| `caption` | — | Short explanation under the card. |

```yaml
- morph: { steps: ["(a+b)^2", "a^2 + 2ab + b^2"], caption: "Expand" }
```

## `counter`

A big glowing number that counts up (or down) inside a progress ring.

| Param | Default | Notes |
|---|---|---|
| `to` | required | Final value (±1e9). |
| `from` | `0` | Start value. |
| `decimals` | `0` | Decimal places shown. |
| `prefix` | — | e.g. `$`. |
| `suffix` | — | e.g. `%`. |
| `label` | — | Caption under the number. |
| `seconds` | `2.5` | Counting time. |

```yaml
- counter: { to: 1250, prefix: "$", label: "revenue" }
```

## `particles`

A swirling particle swarm assembles into a word, then bursts.

| Param | Default | Notes |
|---|---|---|
| `word` | required | At most 24 characters. |
| `count` | `300` | Number of particles. |
| `burst` | `true` | Explode the word at the end. |
| `color` | `primary` | `primary`, `secondary` or `accent`. |

## `kinetic`

Kinetic typography: words fly in one by one; emphasized words slam in bigger.

| Param | Default | Notes |
|---|---|---|
| `text` | required | At most 40 words. |
| `emphasis` | `[]` | Words that slam in bigger. |
| `color` | `accent` | Color of the emphasized words. |

## `field`

Flowing vector-field streamlines colored by speed.

| Param | Default | Notes |
|---|---|---|
| `kind` | required | `vortex`, `source`, `sink`, `saddle`, `wave` or `dipole`. |
| `label` | — | Caption under the field. |
| `seconds` | `4.0` | How long the flow runs. |

## `zoom`

Camera push-in/out on the current stage, then it settles back.

| Param | Default | Notes |
|---|---|---|
| `factor` | `1.6` | `>1` pushes in, `<1` pulls out. |
| `hold` | `1.0` | Seconds held at the zoomed framing. |
| `focus` | `center` | `center`, `left`, `right`, `top` or `bottom`. |

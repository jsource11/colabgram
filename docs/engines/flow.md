# flow engine

Diagrams of how a program or a system moves: flowcharts (ordered steps, an IF/ELSE
decision, a WHILE loop with its loop-back arrow), an input → process → output pipeline, a
function "machine" and a client/server sequence diagram with labeled messages. Nodes and
connectors sit on a glass card; the light pen draws every connector and a glowing token
travels along them to show what runs. Layout is automatic (no screen coordinates): the
diagram fits the Director band in landscape, vertical and square frames (flowcharts of
steps snake across wide stages and stack on tall ones) while the caption keeps its full
size; text stays at least size 24 (captions 28) at 854x480. Parts that change during the
scene (loop counter, pipeline contents, machine chips) are on screen only while they are
live. Every color comes from the theme. Specs live in `colabgram/flow/spec.py`, render code
in `colabgram/flow/handlers.py`.

## Primitives

### `flow_steps` (primary: `steps`)

| param | default | meaning |
|---|---|---|
| `steps` | required | 2-5 instructions in order, at most 32 characters each |
| `start` | `Inicio` | first (rounded) node, at most 16 characters |
| `end` | `Fin` | last (rounded) node, at most 16 characters |
| `caption` | none | short line under the diagram |

### `flow_decision` (primary: `question`)

| param | default | meaning |
|---|---|---|
| `question` | required | the yes/no question in the diamond (at most 30 characters) |
| `if_yes` | required | what happens on yes (left branch, labeled `Sí`) |
| `if_no` | required | what happens on no (right branch, labeled `No`) |
| `answer` | `true` | the answer: `true` takes the yes branch, `false` the no one; the other branch dims |
| `caption` | none | short line under the diagram |

### `flow_loop` (primary: `limit`)

| param | default | meaning |
|---|---|---|
| `limit` | required | the loop runs while `var < limit` (0-99) |
| `var` | `contador` | counter name (at most 10 letters, digits or `_`) |
| `initial` | `0` | counter start (0-99); at most 6 turns (`limit - initial`) |
| `caption` | none | short line under the diagram |

Draws `var = initial`, the diamond `¿var < limit?`, the body `var = var + 1`, the loop-back
arrow and the `Fin` exit; the counter beside the body increments on every turn.

### `flow_pipeline` (primary: `examples`)

| param | default | meaning |
|---|---|---|
| `examples` | required | 1-3 `[input, process, output]` triples (at most 24 characters each), shown one after another |
| `labels` | `[Entrada, Proceso, Salida]` | names of the three stages (at most 16 characters) |
| `caption` | none | short line under the diagram |

### `flow_function` (primary: `rule`)

| param | default | meaning |
|---|---|---|
| `rule` | required | expression in `x` the machine applies, e.g. `2*x` (shown as `2 × x`) |
| `name` | `f` | function name shown on the machine (`name(x)`) |
| `inputs` | `[1, 2, 3]` | 1-4 numbers between -1000 and 1000; every output must stay within ±1e6 |
| `caption` | none | short line under the diagram |

Each input chip enters the machine, the output chip comes out and the call
(`doble(3) = 6`) is listed under the machine.

### `flow_sequence` (primary: `messages`)

| param | default | meaning |
|---|---|---|
| `messages` | required | 1-4 messages: `-> text` goes left to right, `<- text` right to left (text at most 28 characters) |
| `left` | `Cliente` | left lifeline |
| `right` | `Servidor` | right lifeline |
| `caption` | none | short line under the diagram |

Time goes down: each message is a slightly slanted arrow between the dashed lifelines,
its label above it.

## Example

```yaml
theme: cyber
scenes:
  - flow_steps: ["Sacar dos rebanadas de pan", "Untar mantequilla de maní", "Juntar las rebanadas"]
  - flow_decision: { question: "¿Está lloviendo?", if_yes: "Llevar paraguas", if_no: "Llevar gafas de sol", answer: false }
  - flow_loop: { limit: 5, caption: "WHILE contador < 5" }
  - flow_pipeline: [["2 + 3", "Sumar", "5"]]
  - flow_function: { rule: "2*x", name: doble, inputs: [3, 5, 10] }
  - flow_sequence: ["-> SYN seq=100", "<- SYN-ACK seq=300 ack=101", "-> ACK seq=101 ack=301"]
```

## Library templates using it

- `what_is_a_computer` — `flow_pipeline` (calculator 2 + 3 → 5, a video game jump, keyboard and photo filter)
- `simple_algorithm` — `flow_steps` (the peanut-butter sandwich in order, then out of order)
- `conditionals_loops` — `flow_decision` (is it raining? both answers) and `flow_loop` (contador < 5)
- `what_is_a_function` — `flow_function` (`doble(x)` with 3, 5, 10 and again with 0, 7, 25), then `f(x) = 2x`
- `tcp_handshake` — `flow_sequence` (SYN / SYN-ACK / ACK, data with seq/ack, FIN / ACK / FIN / ACK)

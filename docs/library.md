# Topic library (v0.5)

The topic library is a set of ready-made, **narrated** lessons. Each topic is an ordinary
ColabGram YAML script plus a small `topic:` metadata block, so you can list it, copy it, edit
it like any script you wrote yourself, and render it.

Each topic follows a reference description: same concepts and,
in most cases, the same worked example. ColabGram improves on it:

- **Voice-over in Spanish** on every scene (`say:`), with the scene stretched to the voice.
- **Subtitles** (`.srt` or burned in) and **background music** ducked under the voice.
- **Signature motion**: materialize, light pen, glass cards and dissolve in every engine,
  in every theme.
- **Social export** for free: vertical, square, GIF and thumbnail (see [voice.md](voice.md)).
- **Editable**: a topic is a script, not a closed video. Change numbers, text, theme or
  voice and render your own version.

v0.5.0 ships the 34 **Math** topics, v0.5.1 the 28 **Computer Science** topics and v0.5.2 the
20 **Physics** topics, 82 in all, built on reusable parametric engines (see [Engines](#engines)).

## Commands

`clg` is the short alias of `colabgram`.

```bash
clg library                         # every topic: id, category, level, title
clg library --level primary         # filter by level (-l)
clg library --category math         # filter by category (-c)
clg library new percentage          # copy a topic to percentage.yaml
clg library new percentage mi_clase.yaml   # ... or to a file you name
clg library new percentage --force  # overwrite an existing file
```

| Option | What it does |
|---|---|
| `--category`, `-c` | only this category: `math`, `cs` (Computer Science), `physics` |
| `--level`, `-l` | only this level: `primary`, `middle`, `high_school`, `university`, `software_engineer` |
| `--force` | (`library new`) overwrite an existing file |

Real output of `clg library --level primary`:

```text
addition_subtraction     math     primary      Sumar y restar en la recta numérica
clock_reading            math     primary      Leer el reloj
counting_with_dots       math     primary      Contar con puntos
fractions_shapes         math     primary      Fracciones con figuras
multiplication_groups    math     primary      La multiplicación como grupos iguales
perimeter_area           math     primary      Perímetro y área
place_value              math     primary      Valor posicional: unidades, decenas y centenas
shapes_symmetry          math     primary      Formas y simetría
binary_numbers           cs       primary      Números binarios con interruptores de luz
simple_algorithm         cs       primary      Algoritmos: instrucciones paso a paso
what_is_a_computer       cs       primary      ¿Qué es una computadora?
gravity                  physics  primary      La gravedad
light_reflection         physics  primary      La reflexión de la luz
magnets                  physics  primary      Imanes
sound_as_waves           physics  primary      El sonido es una onda
```

Topics are ordered by category (`math`, then `cs`, then `physics`), then level (`primary`, `middle`,
`high_school`, `university`, `software_engineer`), then id. `clg library` without filters prints all 82 (full lists in
[Math topics](#math-topics), [Computer Science topics](#computer-science-topics-v051) and
[Physics topics](#physics-topics-v052)).

Copying a topic, then checking and rendering the copy:

```text
$ clg library new percentage
created percentage.yaml from topic percentage
$ clg library new percentage
error: 'percentage.yaml' already exists (use --force to overwrite)
$ clg check percentage.yaml
ok: 7 scenes, theme aurora
$ clg render percentage.yaml -q draft
```

Errors exit with code 1 and say what to do:

```text
$ clg library new pitagoras
error: unknown topic 'pitagoras'; list them with: clg library
$ clg library --level college
error: unknown level 'college'; valid: primary, middle, high_school, university, software_engineer
```

## Editing a copied topic

`clg library new` writes the topic as a plain script, without the `topic:` block, with two
comment lines that say where it came from. The start of `percentage.yaml`:

```yaml
# Porcentajes — colabgram library topic percentage
# Sombrear una cuadrícula de 10 × 10 para entender el porcentaje y unirlo con fracciones y decimales; aplicación: 20 % de descuento sobre 50 dólares.
# render with: clg render <this file>
theme: aurora
music: focus
voice: edge
scenes:
- title:
    text: Porcentajes
    subtitle: 'Por ciento: de cada cien'
  say: Por ciento significa de cada cien. Vamos a verlo con una cuadrícula de cien
    cuadritos.
- grid_fill:
    rows: 10
    cols: 10
    fill: 20
    count: percent
    label: \frac{20}{100} = 0.20 = 20\%
    caption: 20 de 100 cuadritos sombreados
  say: 'La cuadrícula tiene cien cuadritos. Sombreamos veinte: eso es veinte de cada
    cien, el veinte por ciento.'
# ...
```

The file is yours; the library itself never changes. Typical edits:

- **Numbers and example**: change engine parameters, e.g. `fill: 20` → `fill: 35`, and update
  the matching `label`, `caption` and `say:` so picture, text and voice agree.
- **Narration**: rewrite any `say:` line; the scene stretches to the new voice length.
- **Look and sound**: `theme`, `palette`, `font`, `background`, `music` (see [style.md](style.md),
  [music.md](music.md)); `voice`, `subtitles`, `format`, `export` (see [voice.md](voice.md)).
- **Scenes**: delete, reorder or add scenes with any primitive or engine.

Run `clg check <file>` after editing: errors name the scene and the parameter.

## Python API

```python
from colabgram import Video
from colabgram.library import topics, get_topic

len(topics())                     # 82
len(topics(level="primary"))      # 15
topics(category="math", level="university").keys()   # the 10 university topics

get_topic("pythagorean_theorem").title    # 'El teorema de Pitágoras'

v = Video.from_topic("pythagorean_theorem")   # a private copy: edits never touch the library
v.theme = "ink"
v.title("Ahora tú").say("Prueba con un triángulo de lados 6, 8 y 10.")
v.render("pitagoras.mp4")
```

| Name | What it returns |
|---|---|
| `topics(category=None, level=None)` | shipped topics by id (`dict[str, Topic]`), in `clg library` order |
| `get_topic(id)` | one `Topic`: `id`, `category`, `level`, `title`, `description`, `source`, `script` |
| `Video.from_topic(id)` | a `Video` built from the topic, ready to edit, `to_yaml()` or `render()` |

An unknown id raises `ScriptError: unknown topic '<id>'; list them with: clg library`.

## Template format

Templates live in `src/colabgram/library/<category>/<id>.yaml`; the file name is the topic id.
A template is a normal script plus a `topic:` block:

```yaml
topic:
  category: math
  level: middle
  title: "El teorema de Pitágoras"
  description: "Lo que muestra el tema, en una o dos frases."
  source: math_middle_pythagorean_theorem_the_pythagorean_theorem
theme: aurora
music: focus
voice: edge
scenes:
  - title: { text: "El teorema de Pitágoras" }
    say: "Hoy vemos por qué a² + b² = c²."
```

| `topic:` key | Value |
|---|---|
| `category` | `math`, `cs` or `physics` (must match the folder the file is in) |
| `level` | `primary`, `middle`, `high_school`, `university` or `software_engineer` (Computer Science uses `software_engineer` instead of `university`) |
| `title` | Spanish title shown by `clg library` |
| `description` | what the topic shows |
| `source` | the slug of the reference topic the template is based on |

All five keys are required non-empty text and no other key is allowed. Every shipped
template passes `clg check`, narrates every scene in Spanish and round-trips through
`to_dict` / `from_dict` / YAML (checked by `tests/test_library.py`).

## Math topics

The 34 topics of v0.5.0, as listed by `clg library`:

| id | level | title |
|---|---|---|
| `addition_subtraction` | `primary` | Sumar y restar en la recta numérica |
| `clock_reading` | `primary` | Leer el reloj |
| `counting_with_dots` | `primary` | Contar con puntos |
| `fractions_shapes` | `primary` | Fracciones con figuras |
| `multiplication_groups` | `primary` | La multiplicación como grupos iguales |
| `perimeter_area` | `primary` | Perímetro y área |
| `place_value` | `primary` | Valor posicional: unidades, decenas y centenas |
| `shapes_symmetry` | `primary` | Formas y simetría |
| `area_triangle_circle` | `middle` | Área del triángulo y del círculo |
| `cartesian_coordinates` | `middle` | El plano cartesiano |
| `introduction_to_variables` | `middle` | Introducción a las variables |
| `negative_numbers` | `middle` | Números negativos en la recta numérica |
| `percentage` | `middle` | Porcentajes |
| `prime_factorization` | `middle` | Factorización prima |
| `pythagorean_theorem` | `middle` | El teorema de Pitágoras |
| `ratios_proportions` | `middle` | Razones y proporciones |
| `geometric_series` | `high_school` | La serie geométrica |
| `linear_functions` | `high_school` | Funciones lineales: pendiente y ordenada al origen |
| `logarithms` | `high_school` | Logaritmos: la inversa de la exponencial |
| `permutations_combinations` | `high_school` | Permutaciones y combinaciones |
| `quadratic_formula` | `high_school` | Deducir la fórmula cuadrática |
| `quadratic_parabola` | `high_school` | La parábola cuadrática |
| `trig_unit_circle` | `high_school` | Trigonometría: la circunferencia unidad |
| `vectors_2d` | `high_school` | Vectores en 2D |
| `central_limit_theorem` | `university` | Teorema del límite central |
| `chain_rule` | `university` | La regla de la cadena |
| `complex_numbers` | `university` | Números complejos como rotaciones |
| `derivatives` | `university` | La derivada: la recta tangente |
| `eigenvalues_eigenvectors` | `university` | Valores y vectores propios |
| `fourier_series` | `university` | Series de Fourier |
| `matrix_transformations` | `university` | Transformaciones con matrices en 2D |
| `probability_distributions` | `university` | Distribuciones de probabilidad |
| `riemann_sums` | `university` | Sumas de Riemann y la integral definida |
| `taylor_series` | `university` | Series de Taylor: aproximar con polinomios |

## Computer Science topics (v0.5.1)

`clg library --category cs` lists them:

| id | level | title |
|---|---|---|
| `binary_numbers` | `primary` | Números binarios con interruptores de luz |
| `simple_algorithm` | `primary` | Algoritmos: instrucciones paso a paso |
| `what_is_a_computer` | `primary` | ¿Qué es una computadora? |
| `arrays` | `middle` | Arreglos |
| `boolean_logic_gates` | `middle` | Compuertas lógicas AND, OR y NOT |
| `conditionals_loops` | `middle` | Condicionales y bucles |
| `what_is_a_function` | `middle` | ¿Qué es una función? |
| `big_o` | `high_school` | Notación Big-O |
| `binary_search` | `high_school` | Búsqueda binaria |
| `bubble_sort` | `high_school` | Ordenamiento burbuja |
| `graph_traversal` | `high_school` | Recorrido de grafos: BFS y DFS |
| `hash_tables` | `high_school` | Tablas hash |
| `recursion` | `high_school` | Recursión: la pila de llamadas |
| `a_star` | `software_engineer` | Búsqueda A* |
| `b_trees_lsm` | `software_engineer` | Índices de bases de datos: B-trees y LSM-trees |
| `backpropagation` | `software_engineer` | Retropropagación |
| `binary_trees` | `software_engineer` | Árboles binarios de búsqueda |
| `cap_theorem` | `software_engineer` | Teorema CAP |
| `consistent_hashing` | `software_engineer` | Hashing consistente |
| `dijkstra` | `software_engineer` | Algoritmo de Dijkstra |
| `dynamic_programming` | `software_engineer` | Programación dinámica: Fibonacci |
| `git_internals` | `software_engineer` | Git por dentro: el DAG de commits |
| `merge_sort` | `software_engineer` | Merge sort |
| `neural_network_forward_pass` | `software_engineer` | Paso hacia adelante en una red neuronal |
| `quicksort` | `software_engineer` | Quicksort |
| `rsa_encryption` | `software_engineer` | Cifrado RSA paso a paso |
| `tcp_handshake` | `software_engineer` | TCP: saludo de tres vías |
| `transformer_attention` | `software_engineer` | Autoatención en un Transformer |

## Physics topics (v0.5.2)

`clg library --category physics` lists the 20 2D topics. The other two Physics topics,
`quantum_superposition` and `maxwells_equations`, move to 0.8.0.

| id | level | title |
|---|---|---|
| `gravity` | `primary` | La gravedad |
| `light_reflection` | `primary` | La reflexión de la luz |
| `magnets` | `primary` | Imanes |
| `sound_as_waves` | `primary` | El sonido es una onda |
| `newtons_first_law` | `middle` | Primera ley de Newton |
| `newtons_second_law` | `middle` | Segunda ley de Newton |
| `simple_machines` | `middle` | Máquinas simples |
| `speed_vs_velocity` | `middle` | Rapidez y velocidad |
| `states_of_matter` | `middle` | Estados de la materia |
| `waves` | `middle` | Ondas: sus propiedades |
| `circular_motion` | `high_school` | Movimiento circular |
| `conservation_of_momentum` | `high_school` | Conservación del momento |
| `electric_fields` | `high_school` | Campos eléctricos |
| `ohms_law` | `high_school` | Ley de Ohm |
| `projectile_motion` | `high_school` | Tiro parabólico |
| `work_and_energy` | `high_school` | Trabajo y energía |
| `entropy` | `university` | Entropía |
| `simple_harmonic_oscillator` | `university` | Oscilador armónico simple |
| `special_relativity` | `university` | Relatividad especial |
| `wave_interference` | `university` | Interferencia de ondas: la doble rendija |

## Engines

The topics are built from reusable parametric engines, usable in your own scripts too
(`clg primitives` lists their parameters):

| Engine | Used for | Docs |
|---|---|---|
| `numberline` | hops, marks, mirrored values, stacked lines (chain rule) | [engines/numberline.md](engines/numberline.md) |
| `grid` | dot groups, unit squares, 10×10 shading, place-value blocks, ratio bars | [engines/grid.md](engines/grid.md) |
| `axes` | function plots, parameter sweeps, secant→tangent, Riemann sums, partial sums, distributions | [engines/axes.md](engines/axes.md) |
| `plane` | vectors, matrix transforms of the plane, eigenvectors, complex rotations | [engines/plane.md](engines/plane.md) |
| `geometry` | polygons, symmetry, area proofs, fractions of shapes, unit circle, clock | [engines/geometry.md](engines/geometry.md) |
| `tree` | factor trees, choice trees, binary search trees, AVL rotations, B+-trees, LSM trees | [engines/tree.md](engines/tree.md) |
| `array` | indexed boxes and pointers, sorting bars, partitioning, merge sort, binary search, hash buckets | [engines/array.md](engines/array.md) |
| `graph` | weighted graphs, BFS/DFS, Dijkstra, A* on a grid, Git commit DAG, CAP, consistent hashing ring | [engines/graph.md](engines/graph.md) |
| `flow` | flowcharts, input→process→output, function machines, client/server sequence diagrams | [engines/flow.md](engines/flow.md) |
| `bits` | binary switches, logic gates with truth tables, RSA step by step | [engines/bits.md](engines/bits.md) |
| `stack` | call stacks, Fibonacci call trees with memoization, DP tables | [engines/stack.md](engines/stack.md) |
| `motion` | falling, pushed and colliding bodies with v, F and p vectors, projectiles, circular motion; synced energy bars, x(t)/v(t)/phase panels, moving clocks and rulers | [engines/motion.md](engines/motion.md) |
| `wave` | transverse rope waves, sound as compressions and rarefactions, two-source interference, double slit | [engines/wave.md](engines/wave.md) |
| `field` | electric field lines of charges and dipoles with a test charge, bar magnets attracting and repelling | [engines/field.md](engines/field.md) |
| `box` | particles in a container: states of matter and heating changes, entropy and microstates | [engines/box.md](engines/box.md) |
| `apparatus` | mirrors and rays, lever, pulley and incline, water-pipe analogy and circuit for Ohm's law | [engines/apparatus.md](engines/apparatus.md) |
| `typo` | headlines with accent words and kicker, section labels, typewriter text with cursor (v0.6.0 style) | [engines/typo.md](engines/typo.md) |
| `panels` | accent-bar card lists with status pills, numbered lists, chips, dashed call-to-action box | [engines/panels.md](engines/panels.md) |
| `icons` | hero icon in a turning dashed ring, icon tiles, giant glowing numbers, tilted stamp, highlighter band | [engines/icons.md](engines/icons.md) |
| `motionfx` | glowing waveform, orbit diagram with icon nodes, top progress bar option | [engines/motionfx.md](engines/motionfx.md) |
| `three_d` | real 3D on a turning camera: surfaces z = f(x, y) with contours, the `camera` scene key (v0.8.2) | [engines/three_d.md](engines/three_d.md) |
| `network`, `backprop`, `attention` (neural) | neural networks, gradient flow, self-attention heatmaps | [neural.md](neural.md) |

## Roadmap

The library grows one category per release:

- **0.5.0** Math: engines + 34 topics
- **0.5.1** Computer Science: 5 new engines + 28 topics
- **0.5.2** Physics: 5 new engines + 20 2D topics (latest library release); `quantum_superposition` and
  `maxwells_equations` move to 0.8.0
- **0.5.3** Chemistry, Biology and Economics (moved after 1.0: 0.6 style, 0.7 generate, 0.8 motion and 1.0 Studio come first)

# Neural networks (v0.2)

Native colabgram primitives for explaining neural networks, inspired by ideas from ManimML
(MIT) and rewritten in the colabgram motion language. All work in every theme.

Full example: [`examples/neural_demo.yaml`](../examples/neural_demo.yaml).

## `network`

Glowing neurons joined by edges of light; signal pulses run forward layer by layer.

| Param | Default | Notes |
|---|---|---|
| `layers` | required | Neurons per layer, e.g. `[3, 5, 2]` (1-8 layers, 1-12 each; large layers show an ellipsis). |
| `labels` | `[]` | Optional name under each layer. |
| `caption` | — | Short line under the network. |
| `forward` | `true` | Play a forward pass (signal pulses). |

```yaml
- network: { layers: [3, 5, 2], labels: ["input", "hidden", "output"] }
```

## `backprop`

Gradients flow backwards; edges recolor and thicken by gradient magnitude. Reuses the network
already on stage when it has the same shape.

| Param | Default | Notes |
|---|---|---|
| `layers` | required | Same format as `network`. |
| `labels` | `[]` | Optional name under each layer. |
| `caption` | default text | Short line under the network. |
| `seed` | `0` | Seed for the pseudo-gradient values. |

## `conv`

A glowing kernel slides over an input grid, producing the feature map cell by cell.

| Param | Default | Notes |
|---|---|---|
| `size` | `6` | Input grid side (5-9). |
| `kernel` | `3` | Kernel side (2-4). |
| `numbers` | `false` | Show the cell values. |
| `caption` | — | Short line under the convolution. |
| `seed` | `0` | Seed for the pseudo-values. |

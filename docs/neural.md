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

## `attention`

Scaled dot-product self-attention. The tokens (one per row) project to the Q, K and V
matrices (heat colors, no numbers); each query row is compared with every key and the score
matrix `QKᵀ/√dₖ` fills in row by row as a heatmap with its values; softmax then replaces the
scores with row weights (the heat follows); finally a cursor walks the weight rows while
each output row `AV` (the weighted sum of V) lights up. The full formula
`Attention(Q,K,V) = softmax(QKᵀ/√dₖ)V` closes the scene. The values are seeded pseudo-data
(dₖ = 3).

| Param | Default | Notes |
|---|---|---|
| `tokens` | required | 2-5 tokens (words) of at most 8 characters. |
| `formula` | `true` | End with the full attention formula. |
| `caption` | — | Short line under the matrices. |
| `seed` | `0` | Seed for the pseudo-values. |

```yaml
- attention: { tokens: ["El", "gato", "come", "pescado"] }
```

## Library templates using it

- `backpropagation` — `network` [3, 4, 2] forward, the loss, `backprop` with the chain rule and the gradient step
- `neural_network_forward_pass` — `network` [3, 4, 4, 2], weighted sum, ReLU and softmax
- `transformer_attention` — `attention` over four tokens, then the attention formula

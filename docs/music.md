# Background music (v0.2)

colabgram can add calm, contemplative background music to every video.

**No third-party music is bundled or imitated note for note.** 3Blue1Brown's music is
copyrighted (Vincent Rubinetti); colabgram does not ship it. Instead it **synthesizes original
music procedurally** (numpy, no samples), deterministic per seed, or mixes an audio file you
own or have a license for.

## Presets

| Preset | Character |
|---|---|
| `ambient` | warm, slow-moving pads with sparse bell-like notes; calm and spacious |
| `curious` | minor-key, gently questioning arpeggios over soft pads; for explanations |
| `uplifting` | bright major colours, a little more movement; for reveals and conclusions |
| `focus` | dark, minimal and steady; a low drone with rare notes that stays out of the way |

## Script

```yaml
music: ambient            # shorthand: preset with default volume/fade
# or
music:
  source: curious         # preset name or audio file (.aac .flac .m4a .mp3 .ogg .opus .wav)
  volume: 0.35            # 0-1, default 0.35
  fade: 2.0               # seconds of fade in/out, default 2.0
  seed: 7                 # presets only: a different, reproducible variation
```

File paths resolve relative to the script's folder. The music is trimmed or looped to the
video length, faded in and out, and muxed into the mp4. Remove the key for a silent video.

## Python

```python
v = Video(theme="aurora", music="ambient")
v.music("mi_tema.mp3", volume=0.25, fade=3)
v.music(None)  # silence
```

## CLI

```bash
colabgram render guion.yaml --music uplifting   # override the script's music
colabgram render guion.yaml --no-music          # render silent
```

`--music` and `--no-music` cannot be combined. Mixing requires `ffmpeg` and `ffprobe`.

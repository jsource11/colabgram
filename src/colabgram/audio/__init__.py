"""Background music: original procedural synthesis and ffmpeg mixing (v0.2).

No samples and no third-party music are bundled; see docs/music.md.
"""

from .synth import MAX_SECONDS, PRESETS, SAMPLE_RATE, Preset, synthesize, write_wav

__all__ = ["MAX_SECONDS", "PRESETS", "SAMPLE_RATE", "Preset", "synthesize", "write_wav"]

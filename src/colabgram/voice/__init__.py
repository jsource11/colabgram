"""Voice-over (v0.4): text-to-speech for per-scene `say` text, see docs/voice.md.

Engines are optional (``pip install 'colabgram[voice]'``) and imported only when speaking:
``edge`` (Microsoft Edge online voices, needs internet) and ``piper`` (offline; the voice
model is downloaded once to the user cache, or given as a ``.onnx`` path).
"""

ENGINES = ("edge", "piper")
DEFAULT_VOICES = {"edge": "es-MX-DaliaNeural", "piper": "es_MX-ald-medium"}
VOICE_KEYS = ("engine", "voice", "speed")
DEFAULT_SPEEDS = {"edge": 1.0, "piper": 1.0}
SPEED_RANGE = (0.5, 2.0)

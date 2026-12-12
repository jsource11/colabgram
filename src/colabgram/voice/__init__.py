"""Voice-over (v0.4): text-to-speech for per-scene `say` text, see docs/voice.md.

Engines are optional (``pip install 'colabgram[voice]'``) and imported only when speaking:
``edge`` (Microsoft Edge online voices, needs internet) and ``piper`` (offline; the voice
model is downloaded once to the user cache, or given as a ``.onnx`` path). ``omnivoice``
(``pip install 'colabgram[omnivoice]'``, GPU recommended) clones the bundled ``colabgram``
voice or a ``.pt`` voice prompt and speaks each sentence with ``pause_ms`` between them.
"""

ENGINES = ("edge", "piper", "omnivoice")
DEFAULT_VOICES = {"edge": "es-MX-JorgeNeural", "piper": "es_MX-ald-medium", "omnivoice": "colabgram"}
VOICE_KEYS = ("engine", "voice", "speed", "pause_ms")
DEFAULT_SPEEDS = {"edge": 1.0, "piper": 1.0, "omnivoice": 0.95}
SPEED_RANGE = (0.5, 2.0)
DEFAULT_PAUSE_MS = 450  # silence between omnivoice sentences
PAUSE_RANGE = (0, 3000)

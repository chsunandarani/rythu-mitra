"""
Text-to-speech with a chain of providers, so the agent always talks.

Order (change with TTS_PROVIDERS in .env, e.g. "edge,gemini"):
  1. sarvam  - best Indian voices, needs credits
  2. gemini  - same key as the brain, speaks Telugu and 100+ languages, a bit slower
  3. edge    - free Microsoft Edge "read aloud" voices, no key, fast
  (4. if all fail, the browser's own voice; most laptops have no Telugu voice)

What broke and why this exists: the Sarvam account ran out of credits (HTTP 402),
so the agent went silent. If a provider says "no credits" or "bad key", we stop
calling it for the rest of the session instead of wasting a call every turn.

speak() returns (base64_audio, mime_type) or (None, None).
"""
import base64
import io
import os
import struct

import httpx

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# Microsoft Edge neural voices per language (female voices; Telugu = Shruti).
EDGE_VOICES = {
    "te-IN": "te-IN-ShrutiNeural",
    "en-IN": "en-IN-NeerjaNeural",
    "hi-IN": "hi-IN-SwaraNeural",
    "ta-IN": "ta-IN-PallaviNeural",
    "kn-IN": "kn-IN-SapnaNeural",
    "ml-IN": "ml-IN-SobhanaNeural",
    "mr-IN": "mr-IN-AarohiNeural",
    "bn-IN": "bn-IN-TanishaaNeural",
    "gu-IN": "gu-IN-DhwaniNeural",
    "pa-IN": "pa-IN-VaaniNeural",
    "od-IN": "or-IN-SubhasiniNeural",
}

last_error: str | None = None      # shown on screen by app.py for debugging
last_provider: str | None = None   # which provider actually spoke
_disabled: set[str] = set()        # providers that said "no credits / bad key"


async def speak(text: str, language: str) -> tuple[str | None, str | None]:
    global last_error, last_provider
    last_error, last_provider = None, None
    if not text:
        return None, None

    order = os.getenv("TTS_PROVIDERS", "sarvam,gemini,edge")
    errors = []
    for name in [p.strip().lower() for p in order.split(",") if p.strip()]:
        if name in _disabled:
            continue
        fn = {"sarvam": _sarvam, "gemini": _gemini, "edge": _edge}.get(name)
        if fn is None:
            continue
        try:
            audio_b64, mime = await fn(text, language)
            if audio_b64:
                last_provider = name
                if errors:
                    print(f"[tts] spoke with {name} after: {' | '.join(errors)[:200]}")
                return audio_b64, mime
            errors.append(f"{name}: no audio")
        except PermanentError as e:
            _disabled.add(name)
            errors.append(f"{name}: {e} (skipping {name} from now on)")
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: {str(e)[:150]}")

    last_error = "All voices failed -> " + " | ".join(errors)
    print(f"[tts] {last_error}")
    return None, None


class PermanentError(Exception):
    """No credits / bad key: retrying this provider is pointless."""


# ---------------------------------------------------------------- Sarvam
async def _sarvam(text: str, language: str):
    api_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    if not api_key:
        raise PermanentError("no SARVAM_API_KEY")
    payload = {
        "text": text[:2000],
        "target_language_code": language,
        "model": os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"),
        "speaker": os.getenv("SARVAM_TTS_SPEAKER", "ishita"),
        "pace": float(os.getenv("SARVAM_TTS_PACE", "0.95")),
    }
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(SARVAM_TTS_URL, headers={"api-subscription-key": api_key},
                              json=payload)
    if r.status_code in (401, 402, 403):
        raise PermanentError(f"{r.status_code} {r.text[:100]}")
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code} {r.text[:120]}")
    audios = r.json().get("audios") or []
    return (audios[0], "audio/wav") if audios else (None, None)


# ---------------------------------------------------------------- Gemini
async def _gemini(text: str, language: str):
    payload = {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {
                "voiceName": os.getenv("GEMINI_TTS_VOICE", "Kore")}}},
        },
    }
    model = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(GEMINI_URL.format(model=model),
                              headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()},
                              json=payload)
    if r.status_code in (401, 403, 404):
        raise PermanentError(f"{r.status_code} {r.text[:100]}")
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code} {r.text[:120]}")

    for part in r.json()["candidates"][0]["content"].get("parts", []):
        inline = part.get("inlineData") or part.get("inline_data")
        if not inline:
            continue
        raw = base64.b64decode(inline["data"])
        mime = (inline.get("mimeType") or inline.get("mime_type") or "").lower()
        if raw[:4] == b"RIFF":                       # already a WAV file
            return base64.b64encode(raw).decode(), "audio/wav"
        # Otherwise it's raw 16-bit PCM, e.g. "audio/l16;codec=pcm;rate=24000"
        rate = 24000
        if "rate=" in mime:
            try:
                rate = int(mime.split("rate=")[1].split(";")[0])
            except ValueError:
                pass
        return base64.b64encode(_pcm_to_wav(raw, rate)).decode(), "audio/wav"
    return None, None


def _pcm_to_wav(pcm: bytes, rate: int, channels: int = 1, bits: int = 16) -> bytes:
    """Wrap raw PCM in a 44-byte WAV header so browsers can play it."""
    byte_rate = rate * channels * bits // 8
    header = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVE"
    header += b"fmt " + struct.pack("<IHHIIHH", 16, 1, channels, rate, byte_rate,
                                    channels * bits // 8, bits)
    header += b"data" + struct.pack("<I", len(pcm))
    return header + pcm


# ---------------------------------------------------------------- Edge
async def _edge(text: str, language: str):
    import edge_tts  # imported here so the app still starts if it isn't installed

    voice = os.getenv("EDGE_TTS_VOICE") or EDGE_VOICES.get(language, "en-IN-NeerjaNeural")
    buf = io.BytesIO()
    communicate = edge_tts.Communicate(text, voice, rate=os.getenv("EDGE_TTS_RATE", "-5%"))
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            buf.write(chunk["data"])
    data = buf.getvalue()
    return (base64.b64encode(data).decode(), "audio/mpeg") if data else (None, None)

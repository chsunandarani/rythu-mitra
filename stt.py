"""
Speech-to-text. Sarvam AI (Saaras) first; Gemini as a backup.

Why a backup: during the build the Sarvam account ran out of credits (HTTP 402)
and the whole agent went deaf. Gemini can also listen to audio, so if Sarvam
fails for ANY reason we send the same clip to Gemini instead.
Set STT_PROVIDER=gemini in .env to skip Sarvam completely.
"""
import base64
import os

import httpx

import gemini
from languages import LANGUAGES

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"


async def transcribe(audio_bytes: bytes, filename: str, content_type: str,
                     language: str = "te-IN") -> dict:
    mime = (content_type or "audio/webm").split(";")[0].strip()
    provider = os.getenv("STT_PROVIDER", "sarvam").lower()

    sarvam_error = None
    if provider != "gemini":
        try:
            return await _sarvam(audio_bytes, filename, mime, language)
        except Exception as e:  # noqa: BLE001
            sarvam_error = str(e)
            print(f"[stt] Sarvam failed, trying Gemini: {sarvam_error[:200]}")

    try:
        result = await _gemini(audio_bytes, mime, language)
        result["provider"] = "gemini"
        return result
    except Exception as e:  # noqa: BLE001
        msg = f"Gemini STT failed -> {e}"
        if sarvam_error:
            msg = sarvam_error + " || " + msg
        raise RuntimeError(msg) from e


async def _gemini(audio_bytes: bytes, mime: str, language: str) -> dict:
    """Ask Gemini to write down exactly what was said."""
    lang_name = LANGUAGES.get(language, {}).get("name", "Telugu")
    instruction = (
        f"Transcribe this voice recording from a farmer. The farmer mostly speaks {lang_name}, "
        "possibly mixed with English words. Write the native-language words in their native "
        "script and English words in English letters, exactly as spoken. Do not translate, "
        "do not answer, do not add anything. If there is no clear speech, return an empty string. "
        "Output only the transcript text."
    )
    payload = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": instruction},
                {"inline_data": {"mime_type": mime,
                                 "data": base64.b64encode(audio_bytes).decode()}},
            ],
        }],
        "generationConfig": {"temperature": 0},
    }
    text, _model = await gemini.generate(payload, timeout=40)  # tries backup models too
    return {"transcript": text.strip().strip('"'), "language_code": language}


async def _sarvam(audio_bytes: bytes, filename: str, mime: str, language: str) -> dict:
    """
    Send one recorded clip (webm from Chrome/Android, mp4 from iPhone Safari)
    and get back {"transcript": str, "language_code": str | None}.

    mode="codemix" keeps English words in English and Telugu words in Telugu
    script, e.g. "నా tomato leaves మీద yellow spots వచ్చాయి". That is exactly how
    farmers speak, and the LLM understands it better than a forced translation.
    The REST endpoint only accepts clips up to 30 seconds; the frontend stops at 25.

    If the preferred settings are rejected (HTTP 400/422), we retry with a plainer
    request, so one wrong setting doesn't kill the whole conversation.
    """
    api_key = os.environ["SARVAM_API_KEY"].strip()
    lang = os.getenv("SARVAM_STT_LANGUAGE") or language

    # mime is already cleaned: Chrome's "audio/webm;codecs=opus" -> "audio/webm".
    files = {"file": (filename, audio_bytes, mime)}

    attempts = [
        # 1) best: code-mixed output for the picked language
        {"model": os.getenv("SARVAM_STT_MODEL", "saaras:v4"),
         "mode": os.getenv("SARVAM_STT_MODE", "codemix"), "language_code": lang},
        # 2) plain transcription, same model
        {"model": os.getenv("SARVAM_STT_MODEL", "saaras:v4"), "language_code": lang},
        # 3) older model, auto-detect language
        {"model": "saarika:v2.5", "language_code": "unknown"},
    ]

    errors = []
    async with httpx.AsyncClient(timeout=30) as client:
        for data in attempts:
            r = await client.post(
                SARVAM_STT_URL,
                headers={"api-subscription-key": api_key},
                data=data,
                files=files,
            )
            if r.status_code == 200:
                body = r.json()
                if errors:
                    print(f"[stt] worked with fallback settings {data}")
                return {
                    "transcript": (body.get("transcript") or "").strip(),
                    "language_code": body.get("language_code"),
                }
            errors.append(f"{r.status_code}: {r.text[:200]}")
            # Bad key, no credits or rate limit: retrying with other settings won't help.
            if r.status_code in (401, 402, 403, 429):
                break

    raise RuntimeError("Sarvam STT failed -> " + " | ".join(errors))

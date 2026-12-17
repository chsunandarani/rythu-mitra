"""
One place that calls Gemini, used by llm.py (the brain) and stt.py (backup listener).

Why this exists: during the build Gemini returned 503 "model is experiencing
high demand". Free-tier models get overloaded at busy times. So we try a list
of models in order, with a short wait, instead of failing the farmer's turn.

GEMINI_MODEL           first choice (default gemini-3.6-flash)
GEMINI_FALLBACK_MODELS comma-separated backups, tried in order
"""
import asyncio
import os

import httpx

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# Errors worth trying another model for: overloaded, rate-limited, server error,
# or model name not found/not free for this key.
RETRYABLE = {404, 429, 500, 503}


def models() -> list[str]:
    first = os.getenv("GEMINI_MODEL", "gemini-3.6-flash").strip()
    backups = os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3.5-flash-lite,gemini-3.1-flash-lite")
    out = [first] + [m.strip() for m in backups.split(",") if m.strip()]
    return list(dict.fromkeys(out))  # remove duplicates, keep order


async def generate(payload: dict, timeout: float = 30) -> tuple[str, str]:
    """Returns (answer_text, model_used). Raises RuntimeError if every model fails."""
    api_key = os.environ["GEMINI_API_KEY"].strip()
    errors = []
    async with httpx.AsyncClient(timeout=timeout) as client:
        for i, model in enumerate(models()):
            if i:
                await asyncio.sleep(0.5)  # tiny pause before the next model
            try:
                r = await client.post(URL.format(model=model),
                                      headers={"x-goog-api-key": api_key}, json=payload)
            except httpx.HTTPError as e:
                errors.append(f"{model}: network {e}")
                continue
            if r.status_code == 200:
                parts = r.json()["candidates"][0]["content"].get("parts", [])
                text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                if i:
                    print(f"[gemini] used backup model {model}")
                return text, model
            short = r.text[:150].replace("\n", " ")
            errors.append(f"{model}: {r.status_code} {short}")
            print(f"[gemini] {model} -> {r.status_code}")
            if r.status_code not in RETRYABLE:
                break  # e.g. 400 bad request or 403 bad key: other models won't help
    raise RuntimeError("Gemini failed -> " + " | ".join(errors))

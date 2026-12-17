"""
Run this FIRST:  python check_keys.py
It tests each service on its own, so when something breaks you know which one.
  1. Voice (TTS) - says a Telugu sentence via Sarvam/Gemini/Edge, saves check_out.wav or .mp3
  2. STT         - transcribes that wav back (Sarvam, or Gemini if Sarvam fails)
  3. Gemini      - one conversation turn, prints the JSON
  4. Storage     - writes a test row to SQLite (and Google Sheet if configured)
A failure in one step no longer stops the others.
"""
import asyncio
import base64
import uuid

from dotenv import load_dotenv

load_dotenv()

import llm  # noqa: E402
import storage  # noqa: E402
import stt  # noqa: E402
import tts  # noqa: E402

SAMPLE = "నా టమాటా ఆకుల మీద పసుపు మచ్చలు వచ్చాయి, మూడు రోజుల నుంచి."


async def main():
    print("1) Voice (TTS) ...", end=" ")
    b64, mime = await tts.speak(SAMPLE, "te-IN")
    wav = None
    if b64:
        wav = base64.b64decode(b64)
        ext = "wav" if mime == "audio/wav" else "mp3"
        open(f"check_out.{ext}", "wb").write(wav)
        print(f"ok via {tts.last_provider} ({len(wav)} bytes, saved check_out.{ext} - play it!)")
    else:
        print(f"FAILED\n   {tts.last_error}")

    print("2) Speech-to-text ...", end=" ")
    if wav:
        try:
            out = await stt.transcribe(wav, f"check_out.{ext}", mime, "te-IN")
            print(f"ok via {out.get('provider', 'sarvam')} -> {out['transcript']!r}")
        except Exception as e:  # noqa: BLE001
            print(f"FAILED: {e}")
    else:
        print("skipped (no test audio). Test it with the mic in the app instead.")

    print("3) Gemini ...", end=" ")
    d = await llm.next_turn([], text=SAMPLE, preferred="te-IN")
    print("ok" if d["reply"] != llm.fallback("te-IN") else "FAILED (see [llm] lines above)")
    print("   ", d)

    print("3b) Weather tool (Open-Meteo) ...", end=" ")
    try:
        import tools
        w = await tools.get_weather(place="Guntur")
        print("ok ->", w.get("place"), w.get("now"), "|", w.get("spray_hint") or w.get("error"))
    except Exception as e:  # noqa: BLE001
        print(f"FAILED: {e}")

    print("4) Storage ...", end=" ")
    r = storage.save_report(
        {"crop": "tomato", "symptoms": "TEST ROW - yellow spots", "duration_days": 3,
         "affected_area": "few plants", "severity": "low", "advice_given": "test",
         "farmer_language": "Telugu"},
        phone="0000000000", session_id="check-" + uuid.uuid4().hex[:8], history=[],
    )
    print(f"ok sqlite, google sheet = {r['sheet']}")


asyncio.run(main())

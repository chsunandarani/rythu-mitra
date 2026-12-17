"""
Rythu Mitra - a voice agent for farmers (Telugu + 10 more Indian languages).

One farmer turn = POST /api/turn, then POST /api/tts:

  browser ──audio (+ optional leaf photo)──▶ /api/turn
                     Gemini listens + thinks in ONE call → JSON {heard, reply, tool, done, report}
                     if tool=get_weather → Open-Meteo → Gemini again for the final reply
                     if done → save_report() → SQLite (+ Google Sheet)
  browser ◀── reply text (shown at once) ──┘
  browser ──reply text──▶ /api/tts → voice (Edge / Gemini / Sarvam) → plays it

Text comes back first and the voice is fetched separately, so the farmer can
read the answer while the audio is being made.

Run locally:  py -m uvicorn app:app --reload   then open http://127.0.0.1:8000
"""
import json
import os
import time

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse

load_dotenv()  # reads .env locally; on Render the env vars are set in the dashboard

import llm  # noqa: E402  (imported after load_dotenv on purpose)
import storage  # noqa: E402
import stt  # noqa: E402
import tts  # noqa: E402
from languages import LANGUAGES, valid  # noqa: E402

app = FastAPI(title="Rythu Mitra")
STATIC = os.path.join(os.path.dirname(__file__), "static")
MAX_IMAGE_BYTES = 4_000_000


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"))


@app.get("/reports")
def reports_page():
    return FileResponse(os.path.join(STATIC, "reports.html"))


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/languages")
def languages():
    """The frontend builds its language picker from this list."""
    return [{"code": k, "name": v["name"], "native": v["native"]} for k, v in LANGUAGES.items()]


@app.post("/api/greet")
async def greet(language: str = Form("te-IN")):
    language = valid(language)
    return {"reply": LANGUAGES[language]["greeting"], "language": language}


@app.post("/api/tts")
async def speak(text: str = Form(...), language: str = Form("te-IN")):
    """Used for every agent message and by the 🔊 replay button."""
    t0 = time.perf_counter()
    audio_b64, mime = await tts.speak(text, valid(language))
    return {"audio_b64": audio_b64, "audio_mime": mime, "voice": tts.last_provider,
            "tts_ms": int((time.perf_counter() - t0) * 1000), "debug": tts.last_error}


@app.post("/api/turn")
async def turn(
    session_id: str = Form(...),
    phone: str = Form(""),
    history: str = Form("[]"),           # JSON list kept by the browser
    text: str = Form(""),                # typed message (also handy for live debugging)
    language: str = Form("te-IN"),       # language picked on the start screen
    lat: float | None = Form(None),      # phone GPS, only if the farmer allowed it
    lon: float | None = Form(None),
    audio: UploadFile | None = File(None),
    image: UploadFile | None = File(None),
):
    language = valid(language)
    t0 = time.perf_counter()
    timings = {}
    try:
        hist = json.loads(history)
    except json.JSONDecodeError:
        hist = []
    text = text.strip()

    # --- inputs ---------------------------------------------------------
    audio_in = None
    if audio is not None and not text:
        data = await audio.read()
        mime = (audio.content_type or "audio/webm").split(";")[0].strip()
        print(f"[turn] audio {len(data)} bytes, {mime}")
        if len(data) < 2000:  # under ~0.2 s: the mic caught nothing
            return _retry(language, f"mic recorded almost nothing ({len(data)} bytes)")
        audio_in = (data, mime)

    image_in = None
    if image is not None:
        data = await image.read()
        if 0 < len(data) <= MAX_IMAGE_BYTES:
            image_in = (data, (image.content_type or "image/jpeg").split(";")[0])

    # Optional: separate speech-to-text with Sarvam (needs credits). Default is
    # "gemini", which hears the audio inside the main call below (faster).
    if audio_in and os.getenv("STT_PROVIDER", "gemini").lower() == "sarvam":
        try:
            r = await stt.transcribe(audio_in[0], "clip", audio_in[1], language)
            text, audio_in = r["transcript"], None
            timings["stt_ms"] = int((time.perf_counter() - t0) * 1000)
        except Exception as e:  # noqa: BLE001
            print(f"[stt] sarvam failed, Gemini will listen instead: {str(e)[:150]}")

    if not (audio_in or text or image_in):
        return _retry(language, "nothing to send")

    # --- brain ----------------------------------------------------------
    t1 = time.perf_counter()
    user_turns = sum(1 for t in hist if t.get("role") == "user") + 1
    location = (lat, lon) if lat is not None and lon is not None else None
    d = await llm.next_turn(hist, text=text, audio=audio_in, image=image_in,
                            turn_number=user_turns, preferred=language, location=location)
    timings["llm_ms"] = int((time.perf_counter() - t1) * 1000)

    heard = d["heard"]
    # What goes into the conversation history for the next turn.
    user_line = (heard or "") + (" [sent a photo of the crop]" if image_in else "")

    # --- action: save the report when the crop conversation is done ---------
    saved = None
    if d["done"] and d["report"]:
        full = hist + [{"role": "user", "text": user_line}, {"role": "model", "text": d["reply"]}]
        saved = storage.save_report(d["report"], phone, session_id, full)

    timings["total_ms"] = int((time.perf_counter() - t0) * 1000)
    tool = d.get("tool_used")
    print(f"[turn] {session_id[:8]} heard={heard!r} tool={tool and tool['name']} "
          f"done={d['done']} {timings}")

    return {
        "heard": heard,
        "user_line": user_line.strip(),
        "reply": d["reply"],
        "language": d["language"],
        "done": d["done"],
        "report": d["report"],
        "saved": saved,
        "tool": ({"name": tool["name"], "place": tool.get("place"),
                  "result": tool.get("result")} if tool else None),
        "timings": timings,
        "debug": d.get("error"),
    }


def _retry(language: str, reason: str) -> dict:
    """Ask the farmer to repeat, in their language, without calling the LLM.
    `debug` is shown in small grey text on the page so you can see WHY."""
    print(f"[retry] {reason}")
    return {"heard": "", "user_line": "", "reply": LANGUAGES[language]["retry"],
            "language": language, "done": False, "report": None, "saved": None,
            "tool": None, "timings": {}, "debug": reason, "retry": True}


@app.get("/api/reports")
def reports_json(limit: int = 100):
    return storage.list_reports(limit)

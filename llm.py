"""
The "brain": Gemini decides what to say, whether to use a tool, and when to save.

One farmer turn = usually ONE Gemini call. The farmer's audio (and optional leaf
photo) goes straight into Gemini together with the conversation, and Gemini
returns JSON:
    {"heard", "reply", "language", "tool", "done", "report"}
"heard" is Gemini's own transcript of the audio, so we don't need a separate
speech-to-text call. That removed a whole network round trip per turn.

Tool loop (only when needed): if Gemini asks for get_weather, the server runs
it, adds the result to the conversation, and calls Gemini once more for the
final reply. Max one tool call per turn, so a turn can never loop forever.

Design choice: JSON instead of Gemini's native function calling. Same idea,
but you can print the JSON and see exactly what the model decided.
"""
import base64
import json

import gemini
import tools
from languages import LANGUAGES, valid
from prompt import build_system_prompt


def fallback(language: str) -> str:
    return LANGUAGES[valid(language)]["retry"]


def _history_contents(history: list[dict]) -> list[dict]:
    """history is kept by the browser: [{"role": "user"|"model", "text": ...}, ...]."""
    contents = []
    for turn in history:
        role = "model" if turn.get("role") == "model" else "user"
        contents.append({"role": role, "parts": [{"text": turn.get("text", "")}]})
    return contents


def _user_parts(text: str, audio: tuple[bytes, str] | None,
                image: tuple[bytes, str] | None) -> list[dict]:
    parts = []
    if audio:
        parts.append({"text": "Farmer's latest message is this AUDIO recording:"})
        parts.append({"inline_data": {"mime_type": audio[1],
                                      "data": base64.b64encode(audio[0]).decode()}})
    if text:
        parts.append({"text": text})
    if image:
        parts.append({"text": "The farmer also sent this PHOTO of their crop:"})
        parts.append({"inline_data": {"mime_type": image[1],
                                      "data": base64.b64encode(image[0]).decode()}})
    return parts or [{"text": "(empty message)"}]


async def next_turn(history: list[dict], *, text: str = "", audio=None, image=None,
                    turn_number: int = 1, preferred: str = "te-IN",
                    location: tuple[float, float] | None = None) -> dict:
    """
    Returns {"heard", "reply", "language", "done", "report", "tool_used", "error"}.
    Never raises: on failure it returns a polite "please repeat" in the farmer's language.
    """
    preferred = valid(preferred)
    system = build_system_prompt(preferred, has_location=location is not None)
    if turn_number >= 6:
        # Hard stop so a confused crop conversation can't go on forever.
        system += ("\n\nThis is turn %d. If a crop problem is being discussed, wrap up now: "
                   "give first advice, set done=true and fill the report." % turn_number)

    contents = _history_contents(history)
    contents.append({"role": "user", "parts": _user_parts(text, audio, image)})
    # Gemini needs the conversation to start with a user turn (our greeting is a model turn).
    while contents and contents[0]["role"] == "model":
        contents.pop(0)

    try:
        data = await _ask(system, contents)
        tool_used = None

        tool = data.get("tool")
        if isinstance(tool, dict) and tool.get("name") == "get_weather":
            place = tool.get("place")
            try:
                if place:
                    result = await tools.get_weather(place=place)
                elif location:
                    result = await tools.get_weather(lat=location[0], lon=location[1])
                else:
                    result = {"error": "No place given and no phone location."}
            except Exception as e:  # noqa: BLE001
                result = {"error": f"Weather service unavailable: {e}"}
            tool_used = {"name": "get_weather", "place": place or "phone location",
                         "result": result}
            print(f"[tool] get_weather({place!r}) -> {str(result)[:150]}")

            # Second call: same conversation + what the model said + the tool result.
            heard = data.get("heard") or text
            contents[-1] = {"role": "user", "parts": [{"text": heard or "(farmer asked about weather)"}]}
            contents.append({"role": "model", "parts": [{"text": json.dumps(data, ensure_ascii=False)}]})
            contents.append({"role": "user", "parts": [{"text":
                "TOOL_RESULT get_weather: " + json.dumps(result, ensure_ascii=False)
                + "\nNow reply to the farmer (tool must be null this time)."}]})
            second = await _ask(system, contents)
            second["heard"] = heard  # keep the transcript from the first call
            data = second

        out = _clean(data, preferred)
        if not out["heard"] and text:
            out["heard"] = text
        out["tool_used"] = tool_used
        return out
    except Exception as e:  # noqa: BLE001
        print(f"[llm] giving up: {str(e)[:300]}")
        return {"heard": text, "reply": fallback(preferred), "language": preferred,
                "done": False, "report": None, "tool_used": None,
                "error": f"LLM unavailable: {str(e)[:300]}"}


async def _ask(system: str, contents: list[dict]) -> dict:
    """One Gemini call that must return JSON. Retries once if the JSON is broken."""
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    last = None
    for _ in range(2):
        text, _model = await gemini.generate(payload, timeout=40)  # tries backup models too
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            last = e
            print(f"[llm] broken JSON, retrying: {text[:120]!r}")
    raise RuntimeError(f"model returned invalid JSON twice: {last}")


def _clean(data: dict, preferred: str) -> dict:
    """Never trust the model's JSON blindly: fill defaults and fix types."""
    language = data.get("language") if data.get("language") in LANGUAGES else preferred
    reply = str(data.get("reply") or fallback(language)).strip()
    done = bool(data.get("done"))
    report = data.get("report") if isinstance(data.get("report"), dict) else None
    if done and report is None:
        done = False  # model said done but gave nothing to save: keep talking
    return {"heard": str(data.get("heard") or "").strip(), "reply": reply,
            "language": language, "done": done, "report": report, "error": None}

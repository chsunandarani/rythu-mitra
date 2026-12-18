# Rythu Mitra · రైతు మిత్ర

A voice agent for farmers. A farmer opens a link on their phone and describes a crop problem out loud, in Telugu, English, a mix of both, or 9 other Indian languages. The agent asks a few follow-up questions, gives simple first advice, and saves a short report that an agronomist can act on.

- **Demo video:** https://drive.google.com/file/d/1_7qncuypAFOagFYUDo0I63S4ipsw-C4s/view?usp=drive_link
- **Live link:** https://rythu-mitra-95wq.onrender.com/ (free tier, so the first load can take about 50 seconds)

## Why I built this

At Zemli I worked on a crop disease app, and I saw that many farmers don't type comfortably. They explain problems by talking, usually in Telugu with English words like "spray" or "yellow spots" mixed in. A form or a chat box doesn't fit that, so the farmer just talks here.

The other half of the problem is the agronomist: they get vague calls and have to ask the same questions every time. So the conversation ends with a clean report they can read in a few seconds.

## What a conversation looks like

1. The farmer enters a phone number (for the call back), picks a language and taps Start.
2. They say something like *"నా tomato leaves మీద yellow spots వచ్చాయి"*.
3. The agent asks only what's missing: which crop, how many days, how much of the field.
4. It gives safe first advice, like removing badly affected leaves and not watering from above. It never names chemicals or doses.
5. It saves a report (crop, symptoms, days, spread, severity, phone) and shows the farmer what was logged.

The farmer can also:
- ask about the weather ("Will it rain tomorrow in Guntur? Can I spray?"). The agent checks a live forecast first.
- send a leaf photo. The agent describes what it sees and suggests a *possible* cause, not a diagnosis.
- tap 🔊 on any reply to hear it again.

The agronomist opens `/reports` to see all reports, urgent ones first, with a call button and the full conversation.

## How it works

```
Phone ──audio (+ photo)──▶ /api/turn
             Gemini listens and decides in one call → {heard, reply, tool, done, report}
             if tool = get_weather → Open-Meteo forecast → Gemini again for the reply
             if done → save_report() → SQLite (and Google Sheet if set up)
Phone ◀── reply text, shown straight away
Phone ──reply text──▶ /api/tts → voice (Edge, then Gemini, then Sarvam) → plays
```

- **The server keeps no conversation state.** The browser sends the whole conversation with every turn, so any server instance can handle any turn.
- **The model returns JSON**, not native function calls. It does the same job, but I can print it and see exactly what the model decided.
- **Hands-free mode:** after each reply the mic opens by itself and stops about 1.3 seconds after the farmer goes quiet (silence detection in the browser).
- **Hard stop:** after 6 farmer turns the agent has to wrap up and save, so a confused conversation can't loop forever.

## What broke, and what I changed

- **The agent went deaf and silent.** My Sarvam account ran out of credits (HTTP 402) halfway through the build, and Sarvam was doing both listening and speaking. I moved listening to Gemini and made voice output try three providers in order.
- **Gemini returned 503 ("high demand").** The free model was overloaded at a busy hour. The app now tries backup models in order.
- **Replies were slow.** Each turn made four calls one after another (Sarvam, Gemini to transcribe, Gemini to answer, voice). I merged listening and answering into one Gemini call and show the reply text before the voice is ready. Most turns now take 4–6 seconds.
- **One reply took 44 seconds** in my demo. The main model hung and the app waited for the full 40-second timeout before trying the backup. I lowered the timeout so the backup takes over sooner.

## What I left out on purpose

- **Chemical names and doses.** Wrong spray advice can ruin a crop or hurt someone, so the agent hands that off to a human.
- **Speaking the phone number.** Ten spoken digits are the easiest thing to mishear, and a wrong number makes the report useless, so it's typed.
- **Market prices.** I couldn't find a reliable free live source, and I didn't want the agent making up numbers.
- **A real phone call (IVR), login, and streaming audio.** All useful, but too much for the time I had.

## Known limits

- The voice that speaks first (Edge) comes from an unofficial free package. Fine for a demo, not for real use.
- On Render's free tier the app sleeps when idle, and `reports.db` is wiped on every redeploy.
- The greetings for languages other than Telugu and English haven't been checked by native speakers yet.
- I haven't tested much with local crop and disease names spoken in dialect, which is where speech recognition usually struggles.

## Run it locally

You only need a Gemini API key (free from https://aistudio.google.com).

```bash
git clone https://github.com/chsunandarani/rythu-mitra.git
cd rythu-mitra
python -m venv .venv
# Windows: .venv\Scripts\activate      Mac/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
# open .env and paste your GEMINI_API_KEY
python check_keys.py          # tests voice, Gemini, weather and storage one by one
python -m uvicorn app:app --reload
```

Open http://localhost:8000 in Chrome (the mic only works on localhost or HTTPS). Reports are at http://localhost:8000/reports. Typing in the box under the mic skips the audio step, which is handy for debugging.

## Deploy

On Render: **New → Web Service** → pick this repo.
- Build: `pip install -r requirements.txt`
- Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`
- Environment: the same values as `.env`

## Files

| File | What it does |
|---|---|
| `app.py` | Web server: `/api/turn`, `/api/tts`, `/api/reports`, pages |
| `llm.py` | One Gemini call per turn (audio and photo in, JSON out), weather tool loop, turn limit |
| `prompt.py` | The system prompt: language rules, what to ask, safety rules, JSON format |
| `gemini.py` | Calls Gemini and tries backup models on 503/429/404 |
| `tools.py` | `get_weather` using Open-Meteo (free, no key) |
| `tts.py` | Voice output: Edge, Gemini TTS, Sarvam, first one that works |
| `stt.py` | Optional Sarvam speech-to-text (`STT_PROVIDER=sarvam`) |
| `storage.py` | `save_report()` to SQLite, and Google Sheet if configured |
| `languages.py` | The 11 languages, with a greeting and a "please repeat" line for each |
| `static/index.html` | The farmer's page |
| `static/reports.html` | The agronomist's page |
| `check_keys.py` | Tests each service separately |

## Tools used

Google Gemini (listening, reasoning, photo understanding), Microsoft Edge voices via `edge-tts`, Open-Meteo (weather), FastAPI, SQLite, Render. Sarvam AI was used early on for speech until the credits ran out.

I used Claude to plan the project and draft the code. I ran it, tested it on my phone, fixed what broke, and can explain every part.

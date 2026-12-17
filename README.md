# Rythu Mitra · రైతు మిత్ర

A voice agent for farmers. A farmer opens a link on their phone and talks in Telugu, English, a mix, or 9 other Indian languages. The agent asks 2–3 follow-up questions, can look at a leaf photo, checks the live weather before giving spray advice, and logs a structured report (crop, symptoms, days, spread, severity, phone) that an agronomist sees on a dashboard with a tap-to-call button.

```
Phone ──audio (+ leaf photo)──▶ /api/turn
                Gemini hears + thinks in ONE call → {heard, reply, tool, done, report}
                tool = get_weather → Open-Meteo (free) → Gemini again for the final reply
                done → save_report() → SQLite (+ Google Sheet) → /reports dashboard
Phone ◀── reply text (shown at once)
Phone ──text──▶ /api/tts → voice (Edge / Gemini / Sarvam, first that works) → 🔊
```

### Features
- **Speak in 11 languages**, mixed with English farm words. Gemini writes down what it heard, so the farmer sees it was understood.
- **Hands-free mode**: the mic opens after each answer and closes by itself when the farmer stops talking (silence detection in the browser), like a phone call.
- **🔊 Listen again** on every agent message (audio is cached, replays instantly).
- **📷 Leaf photo**: Gemini describes what it sees and gives a *possible* cause, never a sure diagnosis.
- **🌦 Weather tool**: "Will it rain tomorrow in Guntur, can I spray?" → live forecast → spray advice. Works from a place name or phone GPS.
- **Report card** at the end + **agronomist dashboard** at `/reports` (urgent first, filters, call button, transcript).
- **Never goes silent/deaf**: backup Gemini models if one is overloaded; three voice providers in a chain.
- Error details show as small grey ⚠ lines while building. Add `?debug=0` to the link for real users.

## Files

| File | What it does | Change it when… |
|---|---|---|
| `prompt.py` | System prompt | they ask you to change behaviour, tone, questions, fields |
| `languages.py` | The 11 supported languages, greeting + "please repeat" line for each | adding/removing a language |
| `app.py` | Web server: `/api/turn` (listen + think + save), `/api/tts` (voice), `/reports` | adding an endpoint or a step |
| `tools.py` | `get_weather` via Open-Meteo (free, no key) | adding another tool |
| `gemini.py` | Calls Gemini, tries backup models on 503/429 | model list |
| `stt.py` | Optional separate Sarvam speech-to-text (`STT_PROVIDER=sarvam`); Gemini listens by default | only if you use Sarvam |
| `llm.py` | One Gemini call per turn (audio + photo in), JSON out, tool loop, turn cap | switching model/provider |
| `tts.py` | Voice chain: Sarvam → Gemini TTS → Edge, else browser voice | voice, speed, order |
| `storage.py` | `save_report()` to SQLite + Google Sheet | adding a report column |
| `static/index.html` | Phone UI: languages, hands-free mic, replay, photo, weather card, report card | UI changes |
| `static/reports.html` | Agronomist dashboard | dashboard changes |
| `check_keys.py` | Tests each service separately | first thing to run when anything breaks |

The server is **stateless**: the browser keeps the conversation and sends it every turn. That keeps the code small and makes "scale to 1,000 users" an easy story (any server instance can handle any turn).

---

## Step 1 — Get the keys (15 min)

1. **Sarvam AI**: sign up at https://dashboard.sarvam.ai → API keys → create. Free credits, no card.
2. **Gemini**: https://aistudio.google.com → *Get API key*. In AI Studio, check which **Flash** model is free right now and put its exact ID in `GEMINI_MODEL` (model names change every few months; a 404 from Gemini almost always means a wrong model name).

## Step 2 — Run it on your laptop (15 min)

```bash
cd rythu-voice
python -m venv .venv
# Windows: .venv\Scripts\activate      Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
# open .env and paste SARVAM_API_KEY and GEMINI_API_KEY
python check_keys.py
```

You want four "ok" lines. Play `check_out.wav` to hear the Telugu voice. If step 1 fails with a speaker error, open https://docs.sarvam.ai → Text to Speech → Voices, pick a bulbul:v3 voice, and set `SARVAM_TTS_SPEAKER` in `.env`.

Then:

```bash
uvicorn app:app --reload
```

Open http://localhost:8000 in **Chrome on the same laptop** (browsers only allow the mic on `localhost` or HTTPS). Enter any 10-digit number, press Start, tap the mic, speak, tap again. Open http://localhost:8000/reports to see saved reports.

Watch the terminal: every turn prints what was heard, whether it finished, and how long STT / LLM / TTS took. That line is your best debugging tool.

## Step 3 — Put it on GitHub (10 min)

```bash
git init
git add .
git commit -m "Rythu Mitra voice agent"
```
Create an empty repo on github.com (e.g. `rythu-mitra`), then:
```bash
git remote add origin https://github.com/chsunandarani/rythu-mitra.git
git branch -M main
git push -u origin main
```
Check on GitHub that `.env` and `reports.db` are **not** there (`.gitignore` excludes them).

## Step 4 — Deploy on Render (15 min)

1. https://render.com → sign in with GitHub → **New → Blueprint** → pick the repo. Render reads `render.yaml`.
   (Or **New → Web Service**: build `pip install -r requirements.txt`, start `uvicorn app:app --host 0.0.0.0 --port $PORT`.)
2. When asked for environment variables, paste `SARVAM_API_KEY`, `GEMINI_API_KEY` (leave the Sheet ones empty for now).
3. Wait for "Live". Open `https://<your-app>.onrender.com` **on your phone**. HTTPS is automatic, so the mic works.

Free-tier gotchas (worth mentioning in your note):
- The app **sleeps after ~15 min idle**; the first load then takes ~50 seconds. Open the link yourself a minute before a demo or interview.
- The disk is wiped on every redeploy, so `reports.db` resets. That's why the Google Sheet is the real record.

## Step 5 — Google Sheet for the agronomist (20 min, optional but makes the demo land)

1. https://console.cloud.google.com → create a project → **APIs & Services → Enable APIs** → enable **Google Sheets API**.
2. **IAM & Admin → Service Accounts → Create**. Open it → **Keys → Add key → JSON**. A `.json` file downloads.
3. Create a Google Sheet. Copy its ID from the URL: `docs.google.com/spreadsheets/d/<THIS_PART>/edit`.
4. Click **Share** on the sheet and add the service account's email (`...@...iam.gserviceaccount.com`) as **Editor**.
5. Put the whole JSON file content on **one line** into `GOOGLE_SERVICE_ACCOUNT_JSON`, and the ID into `GOOGLE_SHEET_ID` (in `.env` locally and in Render → Environment).
6. Run `python check_keys.py` again: the last line should say `google sheet = True`, and a TEST row appears. The header row is added automatically.

---

## Step 6 — Test with a real person (the part they care most about)

Give the link to someone else: a farmer you know, a relative on a call, or any Telugu speaker playing a farmer. **Don't coach them.** Record the screen (phone screen recorder) with their permission.

Try these on yourself first, then let them speak freely:
- Pure Telugu: "మా మిరప మొక్కల ఆకులు ముడుచుకుపోతున్నాయి"
- Mixed: "నా tomato leaves మీద yellow spots వచ్చాయి, three days నుంచి"
- Vague: "పంట బాగోలేదు" (the agent should ask which crop)
- Everything at once: crop + symptom + days + area in one sentence (it should NOT re-ask)
- Noise: TV or fan on in the background
- Silence: tap mic and say nothing

Write down **every** failure as it happens: time, what they said, what the agent heard, what went wrong. This becomes your failure log.

## Where it will probably break (check these, then write what you actually saw)

- **STT on crop/disease names** spoken in dialect. Sarvam's `saaras:v4` supports `keyterms` (a list of words to bias towards), a good next fix: crop names like "మిరప", "వరి", "పత్తి".
- **Tap-to-talk confusion**: people forget to tap again to stop. The 25-second auto-stop is the safety net.
- **Latency**: each turn = 3 network calls (STT, LLM, TTS). Look at the `timings` in the terminal/DevTools. If it's slow, the easy wins are a smaller model and browser TTS.
- **The model asking a question the farmer already answered**, or wrapping up too early. Both are prompt fixes in `prompt.py`.
- **iPhone Safari**: records mp4 instead of webm. Sarvam accepts both; test on one iPhone if you can.

## Trade-offs and what I deliberately left out (talking points)

- **Push-to-talk, not always-listening streaming.** Simpler and more reliable on cheap phones and bad networks; costs ~1–3 s extra per turn.
- **Phone number is typed, not spoken.** Spoken 10-digit numbers are the most error-prone thing for STT, and a wrong number makes the whole report useless.
- **No chemical names or doses.** Wrong spray advice can destroy a crop or hurt someone. The agent gives safe first steps and hands off to a human.
- **JSON output instead of native tool calling.** Same effect (the model decides when to save), easier to print and debug live.
- **No photo upload, no login, no real phone call (IVR).** All good "next week" items.

## Live-interview cheat sheet: likely change requests and where to make them

| They ask… | Edit |
|---|---|
| "Also ask whether they sprayed anything" | `prompt.py`: add to the facts list and add `"sprayed_already"` to the report JSON; add the column to `COLUMNS` and the `CREATE TABLE` in `storage.py` (delete `reports.db` locally after changing the table) |
| "Make it speak slower / male voice" | `SARVAM_TTS_PACE` / `SARVAM_TTS_SPEAKER` env vars |
| "Add / remove a language" | only `languages.py` (11 languages already: the ones Sarvam can both hear and speak) |
| "Let it auto-detect the language" | set `SARVAM_STT_LANGUAGE=unknown` in `.env` (less accurate on short clips) |
| "Stop after fewer turns" | `turn_number >= 5` in `llm.py` |
| "Use a different LLM" | only `llm.py` changes; the rest only sees `{reply, language, done, report}` |
| "What if Gemini is down?" | `llm.py` retries once, then returns a polite "please repeat" — the call never crashes |
| "Scale to 1,000 users" | server is stateless → run more instances; move SQLite to Postgres; queue Sheet writes; stream STT/TTS (Sarvam has WebSocket APIs) to cut latency; per-user rate limits; cost per call ≈ STT seconds + TTS characters + LLM tokens |

To debug a turn without a mic, type into the box under the mic button: it skips STT and goes straight to the LLM.

## Tools and AI used

Sarvam AI (Saaras STT, Bulbul TTS), Google Gemini, FastAPI, Google Sheets API, Render. Code drafted with Claude and reviewed, run and modified by me.

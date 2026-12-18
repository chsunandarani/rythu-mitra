# Rythu Mitra · submission note

- **Live link:** https://rythu-mitra-95wq.onrender.com (free tier, so the first load can take about 50 seconds)
- **Video:** https://drive.google.com/file/d/1_7qncuypAFOagFYUDo0I63S4ipsw-C4s/view?usp=drive_link
- **Code:** https://github.com/chsunandarani/rythu-mitra

## Who it's for and why

It's for small farmers who notice a problem in their crop and don't know what to do next. When I worked on a crop disease app at Zemli, I saw that many farmers don't type comfortably, and they explain problems by talking, usually in Telugu with English words mixed in. So here they just talk. At the end, an agronomist gets a short report (crop, symptoms, days, spread, severity, phone number) instead of a vague call, and can call back the urgent ones first.

## What broke, and what I did about it

- **The agent went deaf and silent.** My Sarvam account ran out of credits halfway through, and Sarvam was doing both listening and speaking. I moved listening to Gemini and made the voice try three providers in order, so one service running out doesn't stop the call.
- **Gemini returned "503, high demand"** at a busy hour. I added backup models that are tried in order.
- **Replies were slow** because each turn made four calls one after another. I merged listening and answering into one Gemini call, and the reply text now shows before the voice is ready. Most turns now take 4–6 seconds.
- **One reply took 44 seconds** in my demo video. The main model hung and the app waited for a 40-second timeout before trying the backup. I lowered the timeout to 15 seconds.
- [Add anything that went wrong when the other person tried it.]

## What the other person said / did

[Who tried it (e.g. my uncle, who grows chilli), which language they used, what they asked, where they got stuck, and one thing they said, in their words if possible.]

## What I'd build next with one more week

- Let farmers send a WhatsApp voice note instead of opening a link, since that's what they already use.
- Stream the audio so replies start faster.
- Test with more farmers on local crop and disease names, which is where speech recognition is weakest.
- Add callback status to the agronomist page (called / not called / resolved).

## Tools and AI used

Google Gemini (listening, reasoning, photo understanding), Microsoft Edge voices through `edge-tts`, Open-Meteo for weather, FastAPI, SQLite, Render. Sarvam AI for speech at the start, until the credits ran out.

I used Claude to plan the project and draft the code. I ran it, tested it on my phone, fixed what broke, and can explain every part. Time spent: [about X hours].

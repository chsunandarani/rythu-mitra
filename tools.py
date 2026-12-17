"""
Tools the agent can call. Right now: get_weather.

Why weather: it's the question farmers ask most after "what is wrong with my crop",
and it changes the advice ("rain tomorrow, don't spray today").

Uses Open-Meteo: free, no API key, works for any Indian village/town name.
  1. geocoding: place name -> latitude/longitude
  2. forecast:  latitude/longitude -> current weather + next 3 days
If the farmer allowed location on their phone, we use the GPS position instead.
"""
import httpx

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


async def get_weather(place: str | None = None,
                      lat: float | None = None, lon: float | None = None) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        name = "your location"
        if place:
            r = await client.get(GEOCODE_URL, params={
                "name": place, "count": 1, "countryCode": "IN", "language": "en"})
            results = (r.json() or {}).get("results") or []
            if not results:
                return {"error": f"Could not find a place called '{place}'. Ask for a nearby town."}
            g = results[0]
            lat, lon = g["latitude"], g["longitude"]
            name = ", ".join(x for x in (g.get("name"), g.get("admin2"), g.get("admin1")) if x)
        elif lat is None or lon is None:
            return {"error": "No location. Ask the farmer for their village or nearest town."}

        r = await client.get(FORECAST_URL, params={
            "latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata", "forecast_days": 3,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation",
            "daily": "temperature_2m_max,temperature_2m_min,"
                     "precipitation_probability_max,precipitation_sum",
        })
        r.raise_for_status()
        w = r.json()

    d, c = w["daily"], w["current"]
    days = [
        {"date": d["time"][i],
         "max_c": d["temperature_2m_max"][i], "min_c": d["temperature_2m_min"][i],
         "rain_chance_pct": d["precipitation_probability_max"][i],
         "rain_mm": d["precipitation_sum"][i]}
        for i in range(len(d["time"]))
    ]
    rain_soon = any((x["rain_chance_pct"] or 0) >= 60 for x in days[:2])
    return {
        "place": name,
        "now": {"temp_c": c["temperature_2m"], "humidity_pct": c["relative_humidity_2m"],
                "wind_kmh": c["wind_speed_10m"], "rain_mm": c["precipitation"]},
        "next_days": days,
        # A simple rule the model can use; the model still words the advice.
        "spray_hint": ("Rain likely in the next 48 hours: avoid spraying, it will wash off."
                       if rain_soon else "No heavy rain expected in 48 hours: spraying is OK "
                       "if needed, early morning or evening."),
        "source": "Open-Meteo forecast",
    }

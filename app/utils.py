# app/utils.py
import requests

# ---------- Geocoding (robust: Open-Meteo -> Nominatim -> fallback) ----------
def geocode_city(city: str):
    """
    Resolve a city string to (lat, lon, display_name) with multiple fallbacks.
    """
    city = (city or "").strip()
    if not city:
        raise ValueError("City is empty")

    def normalize(us_city: str) -> str:
        if "," in us_city and "usa" not in us_city.lower() and "united states" not in us_city.lower():
            return us_city + ", USA"
        return us_city

    # 1) Open-Meteo geocoding
    try:
        om_name = normalize(city)
        url = (
            "https://geocoding-api.open-meteo.com/v1/search"
            f"?name={requests.utils.quote(om_name)}&count=1&language=en&format=json"
        )
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        j = r.json()
        if j.get("results"):
            res = j["results"][0]
            return float(res["latitude"]), float(res["longitude"]), f"{res['name']}, {res.get('country_code','')}".strip(", ")
    except Exception:
        pass

    # 2) OpenStreetMap Nominatim
    try:
        nom_name = normalize(city)
        url = "https://nominatim.openstreetmap.org/search"
        params = {"q": nom_name, "format": "json", "limit": 1}
        headers = {"User-Agent": "ClosetAI/1.0 (student project)"}  # required
        r = requests.get(url, params=params, headers=headers, timeout=10)
        r.raise_for_status()
        arr = r.json()
        if arr:
            res = arr[0]
            lat = float(res["lat"])
            lon = float(res["lon"])
            disp = res.get("display_name", nom_name)
            return lat, lon, disp
    except Exception:
        pass

    # 3) Hardcoded fallbacks for common cities
    FALLBACKS = {
        "buffalo, ny": (42.8864, -78.8784, "Buffalo, NY"),
        "miami, fl": (25.7617, -80.1918, "Miami, FL"),
        "new york, ny": (40.7128, -74.0060, "New York, NY"),
        "los angeles, ca": (34.0522, -118.2437, "Los Angeles, CA"),
        "chicago, il": (41.8781, -87.6298, "Chicago, IL"),
        "seattle, wa": (47.6062, -122.3321, "Seattle, WA"),
        "san francisco, ca": (37.7749, -122.4194, "San Francisco, CA"),
    }
    key = city.lower().strip()
    if key in FALLBACKS:
        return FALLBACKS[key]
    key2 = f"{key}, usa"
    for k, v in FALLBACKS.items():
        if k.startswith(key) or k == key2:
            return v

    raise ValueError(f"Could not geocode city: {city}")

# ---------- Weather (in Fahrenheit) ----------
def get_weather_daily(lat: float, lon: float):
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
        "&timezone=auto"
        "&temperature_unit=fahrenheit"   # <— IMPORTANT: return °F
    )
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    d = r.json()["daily"]
    def _round(x): 
        try: 
            return round(float(x), 1)
        except Exception:
            return x
    return {
        "date": d["time"][0],
        "t_min": _round(d["temperature_2m_min"][0]),
        "t_max": _round(d["temperature_2m_max"][0]),
        "precip": _round(d["precipitation_probability_max"][0]),
    }

def thermal_band(t_max: float):
    if t_max <= 45: return "cold"
    if t_max <= 65: return "cool"
    if t_max <= 78: return "mild"
    return "warm"

# ---------- Rule-based outfit picker ----------
def simple_outfit_rules(items, t_max: float, precip: float):
    band = thermal_band(t_max)
    need_outer = band in ["cold", "cool"] or precip >= 40

    def pick(lst): return lst[0] if lst else None

    tops     = [i for i in items if (i.get("category") == "top")]
    bottoms  = [i for i in items if (i.get("category") == "bottom")]
    dresses  = [i for i in items if (i.get("category") == "dress")]
    shoes    = [i for i in items if (i.get("category") == "shoes")]
    outers   = [i for i in items if (i.get("category") == "outerwear")]

    outfit = {}
    if dresses and band in ["mild", "warm"]:
        outfit["dress"] = pick(dresses)
    else:
        outfit["top"] = pick(tops)
        outfit["bottom"] = pick(bottoms)
    outfit["shoes"] = pick(shoes)
    if need_outer:
        outfit["outerwear"] = pick(outers)

    rationale = f"{band.title()} day (t_max={t_max}°F, precip={precip}%). "
    rationale += "Including outerwear. " if need_outer else "No outerwear needed. "
    rationale += "Rule-based selection."
    return outfit, rationale

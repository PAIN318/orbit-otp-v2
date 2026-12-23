# backend/supplier.py
import json
import math
import os
import random
import time
from pathlib import Path
import requests

MOCK = os.getenv("MOCK_MODE", "true").lower() != "false"
BASE = "https://5sim.net/v1"
TTL = int(os.getenv("PRICE_TTL", "60"))
MARKUP = float(os.getenv("MARKUP", "1.3"))
# INR per 1 unit of your 5SIM account currency. No default when live: never guess it.
FX = 1.0 if MOCK else float(os.environ["SUPPLIER_TO_INR"])

CATALOG = json.loads((Path(__file__).parent / "data" / "countries.json").read_text("utf-8"))
_BY_SLUG = {c["slug"]: c for c in CATALOG}
APPS = {"telegram": 1.0, "google": 0.6, "whatsapp": 1.8, "discord": 0.4}
_cache = {}


def find(slug):
    return _BY_SLUG.get(slug)


def _get(path, auth=True, **params):
    headers = {"Accept": "application/json"}
    if auth:
        headers["Authorization"] = f"Bearer {os.environ['FIVESIM_API_KEY']}"
    res = requests.get(BASE + path, headers=headers, params=params, timeout=10)
    res.raise_for_status()
    return res.json()


def _prices(slug):
    """{product: {operator: {cost, count, rate}}}, cached for TTL seconds."""
    hit = _cache.get(slug)
    if hit and hit[0] > time.time():
        return hit[1]
    try:
        data = _get("/guest/prices", auth=False, country=slug).get(slug, {})
    except (requests.RequestException, ValueError, AttributeError):
        data = {}
    _cache[slug] = (time.time() + TTL, data)
    return data


def quote(country):
    live = {} if MOCK else _prices(country["slug"])
    quotes = {}
    for app, factor in APPS.items():
        entry = {"price": round(country["mock_price_inr"] * factor), "in_stock": MOCK,
                 "success_rate": country["success_rate"] if MOCK else None}
        offers = [o for o in live.get(app, {}).values() if o.get("count", 0) > 0]
        if offers:
            best = min(offers, key=lambda o: o["cost"])
            entry = {"price": math.ceil(best["cost"] * FX * MARKUP), "in_stock": True,
                     "success_rate": best.get("rate"), "cost": best["cost"]}
        quotes[app] = entry
    return quotes


def buy(slug, app, max_cost):
    if MOCK:
        return {"ref": "mock", "phone": f"{find(slug)['dial_code']} 00000 {random.randrange(10**5):05d}"}
    data = _get(f"/user/buy/activation/{slug}/any/{app}", maxPrice=max_cost)
    return {"ref": str(data["id"]), "phone": data["phone"]}


def check(ref, age):
    if MOCK:
        return ("RECEIVED", "739412") if age > 6 else ("PENDING", None)
    data = _get(f"/user/check/{ref}")
    if data.get("sms"):
        return "RECEIVED", data["sms"][-1].get("code")
    dead = data["status"] in ("CANCELED", "TIMEOUT", "BANNED")
    return ("EXPIRED" if dead else "PENDING"), None


def cancel(ref):
    if not MOCK:
        _get(f"/user/cancel/{ref}")

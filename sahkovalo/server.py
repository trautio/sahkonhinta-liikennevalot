#!/usr/bin/env python3
"""Sähkövalo – pörssisähkön liikennevalo.

Pieni palvelin ilman ulkoisia riippuvuuksia (vain Python 3 -standardikirjasto).
Tarjoilee web-sivun ja hakee hinnat api.porssisahko.net-palvelusta välimuistin kautta.

Käyttö:  python3 server.py [--host 0.0.0.0] [--port 8080]
"""
import argparse
import json
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

API_URL = "https://api.porssisahko.net/v2/latest-prices.json"
ELERING_URL = "https://dashboard.elering.ee/api/nps/price"
VAT = 0.255  # Suomen ALV 25,5 %
STATIC_DIR = Path(__file__).resolve().parent / "static"

# Välimuisti: tuoreet hinnat haetaan korkeintaan kerran 5 minuutissa
# (klo 14–15 välillä minuutin välein, jotta huomisen hinnat tulevat nopeasti näkyviin).
_cache = {"data": None, "fetched": 0.0}
_lock = threading.Lock()


def _max_age() -> int:
    hour = time.localtime().tm_hour
    return 60 if 13 <= hour <= 15 else 300


def _get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "sahkovalo/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())


def _iso(ms: int) -> str:
    """Millisekunnit -> ISO 8601 UTC, esim. 2026-12-10T22:00:00.000Z"""
    return datetime.fromtimestamp(ms // 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms % 1000:03d}Z"


def fetch_porssisahko() -> list:
    raw = _get_json(API_URL)
    return [{"start": p["startDate"], "end": p["endDate"], "price": p["price"]} for p in raw["prices"]]


def fetch_elering() -> list:
    """Varalähde: Viron kantaverkkoyhtiö Elering. Hinta €/MWh ilman ALV:tä -> snt/kWh sis. ALV."""
    now_ms = int(time.time()) * 1000
    params = urllib.parse.urlencode({"start": _iso(now_ms - 2 * 86400_000), "end": _iso(now_ms + 2 * 86400_000)})
    raw = _get_json(f"{ELERING_URL}?{params}")
    rows = raw["data"]["fi"]
    rows.sort(key=lambda r: r["timestamp"])
    out = []
    for i, r in enumerate(rows):
        start = r["timestamp"]
        # jakson pituus seuraavasta rivistä (15 min, vanhemmassa datassa 60 min)
        length = rows[i + 1]["timestamp"] - start if i + 1 < len(rows) else 900
        if length <= 0 or length > 3600:
            length = 900
        out.append({
            "start": _iso(start * 1000),
            "end": _iso((start + length) * 1000 - 1),
            "price": round(r["price"] / 10 * (1 + VAT), 3),
        })
    return out


SOURCES = [("porssisahko.net", fetch_porssisahko), ("Elering", fetch_elering)]


def get_prices() -> bytes:
    with _lock:
        now = time.time()
        if _cache["data"] is None or now - _cache["fetched"] > _max_age():
            for name, fetch in SOURCES:
                try:
                    prices = sorted(fetch(), key=lambda p: p["start"])
                    if not prices:
                        raise ValueError("tyhjä vastaus")
                    _cache["data"] = json.dumps({"prices": prices, "source": name, "fetched": int(now)}).encode()
                    _cache["fetched"] = now
                    break
                except Exception as exc:
                    print(f"Hintojen haku lähteestä {name} epäonnistui: {exc}", flush=True)
            else:  # kaikki lähteet epäonnistuivat: palautetaan vanha data jos sellainen on
                if _cache["data"] is None:
                    raise RuntimeError("Hintoja ei saatu mistään lähteestä")
                _cache["fetched"] = now - _max_age() + 60  # yritetään uudelleen minuutin päästä
        return _cache["data"]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/prices":
            try:
                body = get_prices()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception:
                self.send_error(502, "Hintojen haku epäonnistui")
            return
        super().do_GET()

    def log_message(self, fmt, *args):
        pass  # hiljainen loki


def main():
    ap = argparse.ArgumentParser(description="Pörssisähkön liikennevalo")
    ap.add_argument("--host", default="0.0.0.0", help="kuunneltava osoite (oletus 0.0.0.0 = koko lähiverkko)")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Sähkövalo käynnissä: http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

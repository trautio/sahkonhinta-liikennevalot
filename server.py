#!/usr/bin/env python3
"""Sähkövalo – pörssisähkön liikennevalo.

Pieni palvelin ilman ulkoisia riippuvuuksia (vain Python 3 -standardikirjasto).
Tarjoilee web-sivun ja hakee hinnat api.porssisahko.net-palvelusta (varalla Elering)
ja pitää ne muistissa, jottei rajapintaa kysytä turhaan.

Käyttö:  python3 server.py [--host 0.0.0.0] [--port 8080]
"""
import argparse
import json
import threading
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

API_URL = "https://api.porssisahko.net/v2/latest-prices.json"
ELERING_URL = "https://dashboard.elering.ee/api/nps/price"
VAT = 0.255  # Suomen ALV 25,5 %
STATIC_DIR = Path(__file__).resolve().parent / "static"

# Välimuisti: julkaistu hinta ei enää muutu, joten rajapintaa kysytään vain, kun hintoja puuttuu:
# käynnistyksen jälkeen ensimmäisellä sivun avauksella sekä klo 14 jälkeen, kunnes huomisen hinnat on saatu.
PUBLISH_HOUR = 14
RETRY_UNPUBLISHED = 300  # s: huomisen hinnat eivät vielä olleet vastauksessa
# Jos kumpikaan lähde ei vastaa, uusintayritysten välit (min). Viimeisen jälkeen luovutetaan
# seuraavaan klo 14:ään (tai palvelimen uudelleenkäynnistykseen) asti.
RETRY_FAILED_MIN = (1, 5, 10, 20, 40, 80)
_cache = {"data": None, "last_start": "", "next_try": 0.0, "failures": 0, "round": None}
_lock = threading.Lock()


def _needed_day(now: float) -> date:
    """Päivä, jonka hinnat pitää olla muistissa: tänään, klo 14 alkaen huominen."""
    local = time.localtime(now)
    day = date(local.tm_year, local.tm_mon, local.tm_mday)
    if local.tm_hour >= PUBLISH_HOUR:
        day += timedelta(days=1)
    return day


def _covered(now: float) -> bool:
    """Onko välimuistissa hinnat tarvittavan päivän viimeiselle tunnille?"""
    if _cache["data"] is None:
        return False
    day = _needed_day(now)
    last = datetime.fromisoformat(_cache["last_start"].replace("Z", "+00:00")).timestamp()
    end = time.localtime(last)
    return (end.tm_year, end.tm_mon, end.tm_mday, end.tm_hour) >= (day.year, day.month, day.day, 23)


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
        if _needed_day(now) != _cache["round"]:  # uusi tarve: yritykset alkavat alusta
            _cache.update(round=_needed_day(now), failures=0, next_try=0.0)
        # 10 s pelivara, koska sivu kysyy noin minuutin välein
        if not _covered(now) and now >= _cache["next_try"] - 10:
            for name, fetch in SOURCES:
                try:
                    prices = sorted(fetch(), key=lambda p: p["start"])
                    if not prices:
                        raise ValueError("tyhjä vastaus")
                    _cache["data"] = json.dumps({"prices": prices, "source": name, "fetched": int(now)}).encode()
                    _cache["last_start"] = prices[-1]["start"]
                    _cache["next_try"] = now + RETRY_UNPUBLISHED
                    _cache["failures"] = 0
                    break
                except Exception as exc:
                    print(f"Hintojen haku lähteestä {name} epäonnistui: {exc}", flush=True)
            else:  # kaikki lähteet epäonnistuivat
                n = _cache["failures"]
                _cache["failures"] = n + 1
                if n < len(RETRY_FAILED_MIN):
                    _cache["next_try"] = now + RETRY_FAILED_MIN[n] * 60
                else:
                    _cache["next_try"] = float("inf")
                    print("Luovutetaan: uusi yritys seuraavan klo 14 jälkeen", flush=True)
        if _cache["data"] is None:
            raise RuntimeError("Hintoja ei saatu mistään lähteestä")
        return _cache["data"]


class Handler(SimpleHTTPRequestHandler):
    # Tiedostotyypit kiinteästi: Windowsissa .js tulisi muuten text/plain-tyyppinä, jolloin selain hylkää service workerin
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".json": "application/json", ".html": "text/html; charset=utf-8"}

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

# Sähkövalo – pörssisähkön liikennevalo

Näyttää tämänhetkisen pörssisähkön hinnan (snt/kWh, sis. ALV) liikennevalona sekä
tämän päivän ja huomisen hinnat graafeina. Ennen klo 14.00 huomisen graafin paikalla
näkyy countdown hintojen julkaisuun.

| Hinta            | Valo                                   |
|------------------|----------------------------------------|
| ≤ 3 snt          | vihreä                                 |
| ≤ 8 snt          | keltainen                              |
| > 8 snt          | punainen                               |
| > 10 snt         | punainen + keltainen varoituskolmio    |
| > 20 snt         | punainen + punainen varoituskolmio     |

Valo näyttää **seuraavien 2 tunnin keskihinnan** (esim. pyykinpesun ajalta), ei pelkkää tämänhetkistä
hintaa. Keskihinta on aikapainotettu keskiarvo, eli se kertoo suoraan mitä kWh maksaa pesun aikana,
hintapiikit mukaan lukien. Hinnan alla näkyvät nykyinen hinta sekä jakson halvin ja kallein kellotunti.
Jakso näkyy graafissa vaaleana taustana. Kesto on vakio `windowHours` tiedostossa `static/index.html`.

Valon alla näkyy myös **halvin aloitusaika** 2 tunnin pesulle: sivu kokeilee aloitusta heti ja jokaisen
tulevan vartin alussa ja valitsee pienimmän keskihinnan. Halvin jakso näkyy graafissa vihreänä
katkoviivakehyksenä. Ennen klo 14 hinnat tunnetaan vain huomisaamuun klo 01 asti, joten ehdotus voi
muuttua huomisen hintojen julkaisun jälkeen (sivu kertoo tästä).

Rajat voi muuttaa tiedoston `static/index.html` alusta (`GREEN_MAX`, `YELLOW_MAX`, `WARN_YELLOW`, `WARN_RED`).

Hintalähteet (15 min hinnat, Suomen hinta-alue FI):

1. **api.porssisahko.net** – ensisijainen lähde.
2. **Elering** (Viron kantaverkkoyhtiö, `dashboard.elering.ee/api/nps/price`) – varalähde, jota käytetään
   automaattisesti jos porssisahko.net ei vastaa. Elering ilmoittaa hinnan €/MWh ilman ALV:tä; palvelin
   muuntaa sen snt/kWh sis. ALV 25,5 % (vakio `VAT` tiedostossa `server.py`).

Sivun alareunassa näkyy, kumpaa lähdettä käytetään. Selain ei voi hakea rajapintoja suoraan
(CORS), joten `server.py` hakee hinnat ja tallentaa ne välimuistiin (5 min, klo 13–15 välillä 1 min).
Jos kumpikaan lähde ei vastaa, näytetään viimeisimmät haetut hinnat ja yritetään minuutin päästä uudelleen.

## Vaatimukset

Ainoastaan Python 3 (Ubuntussa valmiina). Ulkoisia kirjastoja ei tarvita.

## Pikakokeilu

```bash
python3 server.py --port 8080
```

Avaa selaimella http://localhost:8080 tai toiselta lähiverkon laitteelta http://<ubuntu-koneen-IP>:8080.
Pelkästään omalle koneelle näkyväksi: `--host 127.0.0.1`.

## Pysyvä asennus (systemd)

```bash
sudo mkdir -p /opt/sahkovalo
sudo cp -r server.py static /opt/sahkovalo/
sed "s/YOUR_USER/$USER/" sahkovalo.service | sudo tee /etc/systemd/system/sahkovalo.service
sudo systemctl daemon-reload
sudo systemctl enable --now sahkovalo
```

Tila ja lokit: `systemctl status sahkovalo` · `journalctl -u sahkovalo -f`

Jos palomuuri (ufw) on päällä ja haluat näyttää sivun muille lähiverkon laitteille:
`sudo ufw allow 8080/tcp`

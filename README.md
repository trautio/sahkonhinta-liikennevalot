# Sähkövalo – pörssisähkön liikennevalo

Web-sivu, joka näyttää pörssisähkön hinnan (snt/kWh, sis. ALV) liikennevalona sekä tämän päivän ja
huomisen hinnat graafeina. Tarkoitettu pyörimään omassa lähiverkossa esim. Ubuntu-koneella ja
näkymään seinälle kiinnitetyllä tabletilla.

## Ominaisuudet

**Liikennevalo seuraavien 2 tunnin keskihinnan mukaan.** Valo ei näytä pelkkää tämänhetkistä hintaa
vaan seuraavien 2 tunnin keskihinnan – noin pyykinpesun ajan – jottei kone muutu kesken pesun
yllättäen kalliiksi. Keskihinta on aikapainotettu keskiarvo (ei mediaani), eli se kertoo suoraan
mitä kWh maksaa jakson aikana, hintapiikit mukaan lukien.

| Keskihinta 2 h   | Valo                                   |
|------------------|----------------------------------------|
| ≤ 3 snt          | vihreä                                 |
| ≤ 8 snt          | keltainen                              |
| > 8 snt          | punainen                               |
| > 10 snt         | punainen + keltainen varoituskolmio    |
| > 20 snt         | punainen + punainen varoituskolmio     |

Hinnan alla näkyvät tämänhetkinen hinta sekä jakson halvin ja kallein kellotunti.

**Halvin aloitusaika.** Sivu kokeilee aloitusta heti ja jokaisen tulevan vartin alussa ja kertoo,
milloin 2 tunnin jakso on halvimmillaan, paljonko se säästää heti aloittamiseen verrattuna ja kauanko
aloitukseen on aikaa. Ennen klo 14 hinnat tunnetaan vain huomisaamuun klo 01 asti, joten ehdotus voi
vielä muuttua huomisen hintojen julkaisun jälkeen (sivu kertoo tästä).

**Graafit.** Tämän päivän ja huomisen hinnat 15 minuutin pylväinä, väritettyinä samoilla rajoilla
kuin valo. Nykyhetki on merkitty valkoisella viivalla, seuraavat 2 tuntia vaalealla taustalla ja
halvin aloitusjakso vihreällä katkoviivakehyksellä. Hiiren alla näkyy vartin hinta.

**Countdown.** Huomisen hinnat julkaistaan klo 14.00. Sitä ennen huomisen graafin paikalla on
countdown, ja graafi ilmestyy automaattisesti, kun koko päivän hinnat ovat saatavilla.

**Tablettinäkymä.** Vaakatilassa liikennevalo ja tiedot ovat vasemmalla (noin 1/3) ja graafit
oikealla, koko näkymä mahtuu ruudulle ilman vierittämistä ja mitoitus skaalautuu näytön mukaan.
Pystytilassa on oma asettelu. Sivulla on täysnäyttöpainike, ja koodi on tehty toimimaan myös
vanhemmissa laitteissa (esim. Android 8.1 / Chrome 70).

## Hintalähteet

Hinnat ovat 15 minuutin hintoja Suomen hinta-alueelta (FI); hinta on sama koko Suomessa.

1. **api.porssisahko.net** – ensisijainen lähde (snt/kWh sis. ALV).
2. **Elering** (Viron kantaverkkoyhtiö, `dashboard.elering.ee/api/nps/price`) – varalähde, jota
   käytetään automaattisesti, jos porssisahko.net ei vastaa. Elering ilmoittaa hinnan €/MWh ilman
   ALV:tä; palvelin muuntaa sen snt/kWh sis. ALV 25,5 %.

Sivun alareunassa näkyy, kumpaa lähdettä käytetään. Selain ei voi hakea rajapintoja suoraan (CORS),
joten `server.py` hakee hinnat ja pitää ne välimuistissa (5 min, klo 13–15 välillä 1 min). Jos
kumpikaan lähde ei vastaa, näytetään viimeksi haetut hinnat ja yritetään minuutin päästä uudelleen.

Hinnoissa ei ole mukana sähköyhtiön marginaalia eikä siirtomaksua.

## Vaatimukset

Pelkkä Python 3 (Ubuntussa valmiina). Ulkoisia kirjastoja ei tarvita.

## Pikakokeilu

```bash
git clone git@github.com:trautio/sahkonhinta-liikennevalot.git
cd sahkonhinta-liikennevalot
python3 server.py --port 8080
```

Avaa selaimella http://localhost:8080 tai toiselta lähiverkon laitteelta
`http://<ubuntu-koneen-IP>:8080`. Pelkästään omalle koneelle näkyväksi: `--host 127.0.0.1`.

Sivu toimii vain palvelimen kautta avattuna. Jos `static/index.html` avataan suoraan tiedostona,
hintoja ei saada ja valo sekä graafit jäävät tyhjiksi.

## Pysyvä asennus Ubuntuun (systemd)

Repon juuressa:

```bash
sudo mkdir -p /opt/sahkovalo
sudo cp -r server.py static /opt/sahkovalo/
sed "s/YOUR_USER/$USER/" sahkovalo.service | sudo tee /etc/systemd/system/sahkovalo.service
sudo systemctl daemon-reload
sudo systemctl enable --now sahkovalo
```

Tila ja lokit: `systemctl status sahkovalo` · `journalctl -u sahkovalo -f`

Päivitys uuteen versioon: `git pull`, kopioi `server.py` ja `static` uudelleen kansioon
`/opt/sahkovalo/` ja aja `sudo systemctl restart sahkovalo`.

Jos palomuuri (ufw) on päällä ja sivun pitää näkyä muille lähiverkon laitteille:
`sudo ufw allow 8080/tcp`

## Tabletti aloitusnäytölle

Sivulla on manifest, service worker ja kuvakkeet, joten sen voi lisätä aloitusnäytölle
täysnäyttösovelluksena. Huom: selaimet asentavat sivun täysnäyttösovellukseksi vain HTTPS:n kautta
tai osoitteesta `localhost`. Tavallisen lähiverkon `http://`-osoitteen kautta aloitusnäytön kuvake
avaa sivun selaimessa; käytä silloin sivun täysnäyttöpainiketta.

## Asetukset

Tiedostossa `static/index.html`:

- `DEFAULT_LIMITS` – hintarajojen oletukset (snt/kWh). Rajoja voi säätää myös käynnissä olevalla sivulla
  napauttamalla liikennevalon alla olevaa väriselitettä; muutokset tallentuvat kyseisen selaimen muistiin.
- `windowHours` – jakson pituus tunteina, jonka keskihinnan valo näyttää (oletus 2)

Tiedostossa `server.py`:

- `VAT` – arvonlisävero, jolla Eleringin hinnat muunnetaan (oletus 0,255)
- `--host` ja `--port` – kuunneltava osoite ja portti (oletus `0.0.0.0:8080`)

## Tiedostot

| Tiedosto                         | Sisältö                                              |
|----------------------------------|------------------------------------------------------|
| `server.py`                      | Palvelin: hintojen haku, välimuisti, sivun tarjoilu  |
| `static/index.html`              | Sivu: liikennevalo, graafit, countdown               |
| `static/manifest.json`, `sw.js`  | Aloitusnäytölle asentaminen                          |
| `static/icon-192.png`, `icon-512.png` | Sovelluskuvakkeet                               |
| `sahkovalo.service`              | systemd-palvelu Ubuntuun                             |

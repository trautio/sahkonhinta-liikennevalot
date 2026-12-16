# Sähkövalo

Pörssisähkön hinta liikennevalona: valo kertoo seuraavien 2 tunnin keskihinnan.

![Sähkövalo](docs/screenshot.png)

Napauta väriselitettä, niin voit säätää hintarajoja.

## Mitä tarvitaan

- Python 3 (ei lisäkirjastoja)
- Internet-yhteys ja selain
- Laitteen kello Suomen ajassa

## Android-tabletti

1. Asenna [Termux](https://github.com/termux/termux-app/releases) (ei Play-kaupasta).
2. Kirjoita Termuxiin:

   ```bash
   pkg install python git
   git clone https://github.com/trautio/sahkonhinta-liikennevalot.git
   cd sahkonhinta-liikennevalot
   termux-wake-lock
   python server.py --host 127.0.0.1
   ```

3. Avaa selaimella http://localhost:8080 ja paina oikean alakulman koko näytön painiketta.

### Käynnistys automaattisesti (valinnainen)

Asenna [Termux:Boot](https://github.com/termux/termux-boot/releases) samasta lähteestä kuin Termux,
avaa se kerran ja kirjoita Termuxiin:

```bash
mkdir -p ~/.termux/boot
cat > ~/.termux/boot/start.sh <<'END'
#!/data/data/com.termux/files/usr/bin/sh
termux-wake-lock
export TZ=Europe/Helsinki
cd ~/sahkonhinta-liikennevalot && python server.py --host 127.0.0.1
END
chmod +x ~/.termux/boot/start.sh
```

Poista lisäksi molemmilta sovelluksilta akun optimointi Androidin asetuksista.

## Tietokone tai Raspberry Pi

```bash
git clone https://github.com/trautio/sahkonhinta-liikennevalot.git
cd sahkonhinta-liikennevalot
python3 server.py
```

Avaa http://localhost:8080 tai toiselta saman verkon laitteelta `http://<koneen-IP>:8080`.

Pysyvään ajoon Linuxissa on valmis systemd-palvelu [`sahkovalo.service`](sahkovalo.service):
kopioi `server.py` ja `static` kansioon `/opt/sahkovalo/`, vaihda tiedostoon käyttäjänimesi ja ota palvelu käyttöön.

## Hinnat

15 minuutin hinnat sis. ALV: [porssisahko.net](https://porssisahko.net), varalla Elering.
Uusia hintoja haetaan vain, kun niitä puuttuu (käytännössä käynnistyessä ja klo 14 jälkeen).
Jos kumpikaan lähde ei vastaa, yritetään uudelleen 1, 5, 10, 20, 40 ja 80 minuutin päästä ja sitten luovutetaan seuraavaan klo 14:ään asti.

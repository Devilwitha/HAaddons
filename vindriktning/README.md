# IKEA VINDRIKTNING mit Raspberry Pi Pico W / Pico 2 W

ESPHome-Firmware von BolliSoft für den Feinstaubsensor IKEA VINDRIKTNING. Ein Pico W (RP2040) oder
Pico 2 W (RP2350) liest im Gehäuse die Messwerte mit und schickt sie per WLAN an Home Assistant. Der
VINDRIKTNING funktioniert weiter wie vorher, LED-Anzeige inklusive.

Nachbau von [DzurisHome/ESPHome-IKEA-VINDRIKTNING](https://github.com/DzurisHome/ESPHome-IKEA-VINDRIKTNING)
(MIT-Lizenz, © 2025 Dzuriš Home, siehe [LICENSE-DzurisHome](LICENSE-DzurisHome)) – dort für ESP32/ESP8266.

## Was in Home Assistant ankommt
| Entität | Bedeutung |
|---|---|
| Feinstaub PM2.5 | µg/m³, Mittel aus 10 Messungen |
| Luftqualität | Ausgezeichnet, Gut, Mäßig, Ungesund für empfindliche Gruppen, Ungesund, Sehr ungesund, Gefährlich |
| Farbe | Grün / Orange / Rot – wie die LED am Gerät (bis 35 / bis 85 / darüber) |
| Lüfter | läuft gerade (der VINDRIKTNING schaltet ihn zum Messen regelmäßig ein) |
| Temperatur Pico, WLAN-Signal, Gestartet, IP-Adresse | Diagnose |
| Neu starten, Neu starten (abgesicherter Modus) | Knöpfe |

Unterschiede zum Original: Bluetooth-Proxy und BLE fehlen (ESPHome unterstützt Bluetooth auf dem Pico nicht),
MQTT ist weggelassen (HA verbindet sich über die ESPHome-API). „Luftqualität“ und „Farbe“ werden direkt bei jedem
neuen Messwert gesetzt, nicht jede Sekunde abgefragt, und zeigen vor der ersten Messung nichts statt „Rot“.
Die Status-LED des Pico blinkt bei Problemen (kein WLAN, keine Verbindung zu HA).

## Verkabelung
| IKEA-Platine | Pico W / Pico 2 W |
|---|---|
| +5V | **VSYS** (Pin 39) |
| GND | **GND** (Pin 38) |
| REST (Daten des Sensors) | **GP5** (Pin 7) |
| FAN- (Lüfter) | **GP4** (Pin 6) |

Den USB-C-Anschluss des VINDRIKTNING weiter zur Stromversorgung benutzen. Den Pico **nicht gleichzeitig** über
seinen eigenen Micro-USB-Anschluss und die IKEA-Platine versorgen (zum Flashen die IKEA-Platine abstecken).

**Spannung:** Der Feinstaubsensor sendet mit bis zu 4,5 V, am FAN-Pad liegen bei stehendem Lüfter 5 V an. Die
GPIOs des **Pico W (RP2040) vertragen höchstens 3,6 V**. Viele betreiben das direkt verbunden, sicher ist ein
Spannungsteiler je Signal: 1 kΩ vom Pad zum GPIO und 2,2 kΩ vom GPIO nach GND. Die GPIOs des **Pico 2 W (RP2350)
sind 5-V-tolerant**, solange er mit Strom versorgt ist; dort geht es auch ohne.

Sind REST und FAN vertauscht angelötet (PM2.5 bleibt leer, „Lüfter“ springt aber regelmäßig um), in der
ESPHome-Konfiguration `rx_pin` und `fan_pin` tauschen (siehe unten). Jeder andere GPIO geht ebenfalls.

## Fertige Firmware flashen
1. Aus dem neuesten Release [`vindriktning-v…`](https://github.com/Devilwitha/HAaddons/releases)
   `vindriktning-pico-w.uf2` (Pico W) bzw. `vindriktning-pico2-w.uf2` (Pico 2 W) laden.
2. **BOOTSEL** gedrückt halten, Pico per USB an den PC stecken, loslassen. Es erscheint ein Laufwerk
   (`RPI-RP2` bzw. `RP2350`).
3. Die `.uf2`-Datei auf das Laufwerk ziehen. Der Pico startet danach von selbst neu.

## WLAN einrichten
- **Über den Hotspot:** Mit dem Handy ins WLAN **„VINDRIKTNING Einrichtung“** gehen, die Einrichtungsseite öffnet sich
  (sonst `http://192.168.4.1`), eigenes WLAN wählen und Passwort eingeben.
- **Über USB:** Pico am PC lassen, in Chrome/Edge [web.esphome.io](https://web.esphome.io) öffnen → Connect →
  WLAN eintragen.

Danach meldet Home Assistant das neue Gerät unter Einstellungen → Geräte & Dienste („Entdeckt“: ESPHome).

## In ESPHome übernehmen (empfohlen)
Mit dem ESPHome-Add-on erscheint das Gerät dort als „Entdeckt“ → **Übernehmen** („Adopt“). ESPHome legt eine kurze
Konfiguration mit eigenem Namen, Verschlüsselungsschlüssel und deinen WLAN-Daten an und holt den Rest von hier.
Updates spielt ESPHome dann per WLAN ein. Pins ändern oder einen festen Namen setzen:

```yaml
substitutions:
  name: vindriktning-kinderzimmer
  friendly_name: "Luftqualität Kinderzimmer"
  rx_pin: GPIO5
  fan_pin: GPIO4

packages:
  vindriktning: github://Devilwitha/HAaddons/vindriktning/pico_w.yaml@main   # Pico 2 W: pico2_w.yaml

esphome:
  name: ${name}
  name_add_mac_suffix: false
  friendly_name: ${friendly_name}

api:
  encryption:
    key: !secret vindriktning_api_key

wifi:
  ssid: !secret wifi_ssid
  password: !secret wifi_password
```

## Selbst bauen
`pico_w.yaml` bzw. `pico2_w.yaml` zusammen mit `vindriktning.yaml` in den ESPHome-Ordner kopieren und kompilieren,
oder lokal: `pip install esphome` → `esphome compile vindriktning/pico_w.yaml`. Die Datei liegt danach unter
`vindriktning/.esphome/build/vindriktning/.pioenvs/vindriktning/firmware.uf2`.
Jede Änderung an diesem Ordner auf `main` baut per Workflow `vindriktning.yml` ein neues Release.

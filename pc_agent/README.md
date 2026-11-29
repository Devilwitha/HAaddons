# HA PC Agent (Windows & Linux)

Meldet deinen PC an dein eigenes Home Assistant – vergleichbar mit HASS.Agent.
Läuft unter **Windows** und **Linux** (inkl. **Steam Deck / SteamOS** und
**Bazzite**) als Fenster-App mit Infobereich-Symbol (Tray), verbindet sich per
MQTT und legt in HA automatisch ein Gerät an (MQTT-Discovery). Es wird nur an das
in den Einstellungen eingetragene Home Assistant gesendet, sonst nirgendwohin.

## Was in Home Assistant erscheint
- **Kamera „Bildschirm“** – Screenshot des Desktops im eingestellten Takt
- **Sensoren** – CPU, RAM, Temperatur, aktives Fenster, Betriebszeit, letzter Start,
  Datenträger (belegt in %, frei in GB), Download/Upload in Mbit/s (Akku nur bei
  Laptops; Temperatur unter Linux immer, unter Windows nur mit Sensorquelle wie
  LibreHardwareMonitor)
- **Grafikkarte (NVIDIA)** – GPU-Auslastung, GPU-Temperatur, GPU-Speicher (belegt in % und
  genutzt in GB), GPU-Leistung in W, GPU-Lüfter, GPU-Takt und Speichertakt, dazu
  „Grafikkarte“ mit Modell, Treiber, Speichergröße und Leistungsgrenze als Attribute.
  Die Werte kommen aus der NVML-Schnittstelle des NVIDIA-Treibers – es muss nichts
  installiert werden. Was eine Karte nicht meldet, wird nicht angelegt; bei mehreren
  Karten bekommen die weiteren eine Nummer („GPU-Temperatur 2“).
- **Programme & Spielzeit** (abschaltbar):
  - **Aktives Programm** mit **Laufzeit** (seit dem Start des Programms); als Attribute
    Pfad, Startzeit, wie lange es schon im Vordergrund ist und die Zeit heute
  - **Laufende Programme** – Anzahl der Programme mit Fenster, als Attribut die Liste mit
    Laufzeit und Fenstertitel
  - **Aktuelles Spiel**, **Laufzeit aktuelles Spiel**, **Spielt gerade** (an/aus)
  - **Spielzeit heute**, **Bildschirmzeit heute** (mit gestern und den letzten 7 Tagen als
    Attribut), **Meistgenutzt heute** (Top 10 als Attribut)
  - **Benutzer aktiv**, **Leerlauf** (Minuten ohne Maus/Tastatur), **Gesperrt**
- **Knöpfe** – Herunterfahren, Neustart, Sperren, Energie sparen, Herunterfahren abbrechen
- **Medien & Ton** – Lautstärke-Regler, Ton stumm, Mikrofon stumm, Wiedergabe/Pause,
  nächster/vorheriger Titel
- **Programme, Spiele & Links** – eigene Knöpfe, die ein Programm, eine Datei/einen
  Ordner, ein **Steam-Spiel** oder einen **Link** (z. B. Epic-, Ubisoft-, GOG-Spiel,
  Webseite) auf dem PC öffnen
- **Schalter** – Screenshots senden an/aus

## Bedienung
- **Doppelklick auf die .exe** öffnet das **Einstellungsfenster**.
- **Fenster schließen** beendet das Programm **nicht** – es läuft im Infobereich
  (unten rechts neben der Uhr) weiter.
- **Rechtsklick aufs Tray-Symbol:** Einstellungen öffnen, Screenshots pausieren, Protokolle öffnen,
  Beenden.
- **Installierte Version:** im Fenstertitel, unten im Fenster neben dem Status, im Tray-Menü und
  -Tooltip sowie in HA (Gerät → „Firmware“ und Diagnose-Sensor „Agent-Version“).
- **Nur eine Instanz:** Ein zweiter Start (z. B. Doppelklick, obwohl der Agent schon im Infobereich
  läuft) öffnet nur das Fenster der laufenden Instanz und beendet sich – zwei Instanzen würden sich
  beim MQTT-Broker gegenseitig hinauswerfen. Der Linux-Dienst (`--service`) wartet, bis eine von Hand
  gestartete Instanz beendet ist, und übernimmt dann.
- Im Fenster: MQTT-Zugang, Gerätename, Screenshot-Takt/Größe, Sensoren-Takt,
  Abschaltbefehle erlauben, **„Automatisch mit Windows starten“**, sowie
  **„Verbindung testen“** und **„Speichern & Anwenden“**.
- **Programme, Spiele & Links:** Unter „Programm/Datei …“ eine `.exe`, `.lnk` oder
  `.url` wählen, „Steam-Spiel …“ für eine Liste deiner installierten Steam-Spiele, oder
  „Link …“ für einen beliebigen Link mit eigenem Namen, z. B.
  `com.epicgames.launcher://apps/<ID>?action=launch&silent=true`, `uplay://launch/<ID>/0`
  oder `https://…`. Jeder Eintrag wird nach „Speichern & Anwenden“ zu einem Knopf in HA,
  der ihn öffnet. Spiele-Links bekommen ein Gamepad-Symbol, Webseiten ein Globus-Symbol.
  - **Tipp für Epic/Ubisoft/GOG:** Im Launcher eine Desktop-Verknüpfung zum Spiel anlegen
    und diese `.url`-Datei über „Programm/Datei …“ wählen – der Link wird daraus übernommen.
  - Der jeweilige Launcher (Steam, Epic …) muss installiert und angemeldet sein.

## Programme & Spielzeit – was wird wie gezählt?
- Alle 5 Sekunden prüft der Agent, welches Programm im Vordergrund ist. **Bildschirmzeit**
  und die Zeit pro Programm zählen nur, solange der Bildschirm nicht gesperrt ist und du
  Maus oder Tastatur benutzt hast (Einstellung „Inaktiv nach (Minuten)“, Vorgabe 10).
- **Spiele** erkennt der Agent an Steam (gerade gestartetes Spiel) und am Installationsordner
  (`steamapps\common`, Epic Games, GOG, Ubisoft, Xbox, EA, Battle.net, Heroic, Lutris).
  Ein Spiel im Vordergrund zählt auch ohne Maus/Tastatur – Gamepads meldet Windows nicht als
  Eingabe. Läuft es im Hintergrund, zählt es nur, solange du am PC aktiv bist.
- **Keine Spiele:** Wallpaper Engine, Lossless Scaling, OBS Studio, Soundpad und SteamVR
  laufen zwar über Steam, zählen aber nie als Spiel. Eigene Ausnahmen trägst du im Fenster
  unter „Keine Spiele (mit Komma)“ ein: den Namen oder den Ordner des Programms, z. B.
  `Mein Tool, ToolOrdner`. Groß-/Kleinschreibung und Leerzeichen spielen keine Rolle.
  Schon gezählte Spielzeit dieser Programme wird dabei aus `usage.json` entfernt.
- Die Tageswerte liegen in `usage.json` neben der `config.json` (31 Tage Verlauf) und
  beginnen um Mitternacht neu. In HA haben „Spielzeit heute“ und „Bildschirmzeit heute“
  `state_class: total_increasing`, damit landen sie auch in den Langzeit-Statistiken.
- Linux: aktives Programm über `xdotool`/`kdotool`, Fensterliste über `wmctrl`, Leerlauf über
  `xprintidle` (X11) bzw. GNOME, Sperre über `loginctl`. Fehlt ein Werkzeug, wird die
  jeweilige Entität nicht angelegt; Spiele werden immer erkannt.

## Variante A – fertige .exe bauen (empfohlen)
Einmalig, danach brauchst du kein Python mehr auf dem Ziel-PC.
1. Ordner `pc_agent` auf einen PC mit Python 3 kopieren.
2. PowerShell im Ordner öffnen:
   ```powershell
   powershell -ExecutionPolicy Bypass -File build.ps1
   ```
3. Ergebnis: `dist\HA PC Agent.exe`. Diese Datei irgendwohin kopieren und
   doppelklicken. Beim ersten Start öffnet sich das Einstellungsfenster.

### Automatische Updates
Der Agent prüft kurz nach dem Start und dann **jede Stunde**, ob auf GitHub ein neueres
**Release** liegt, und startet danach kurz neu:
- **Windows-.exe:** lädt die neue .exe, tauscht sich selbst aus und startet sofort wieder
  (Meldung „Aktualisiert auf Version …“). Läuft sie 15 s später nicht, wird sie ein zweites Mal
  gestartet. Jeder Schritt steht in `update.log`. Die .exe braucht dafür Schreibrecht in ihrem
  Ordner – also nicht unter „C:\Programme“ ablegen, sondern z. B. unter Dokumente.
- **Aus dem Quelltext** (Raspberry Pi, Steam Deck, Linux, Windows mit `install.ps1`): lädt den
  Quelltext zum Release, prüft ihn (Version, alle Dateien vorhanden, Python-Dateien lesbar),
  ersetzt die Programmdateien und installiert bei Bedarf neue Pakete. Einstellungen und venv
  bleiben. Ein Entwicklungsordner (Git-Checkout, nicht über die Installer eingerichtet) wird
  nicht angefasst.

Abschaltbar im Fenster („Automatisch über GitHub aktualisieren"); dort auch „Update suchen".

**Neue Version veröffentlichen:** Nummer in `version.py` erhöhen und nach `main` pushen.
Der GitHub-Workflow `.github/workflows/pc-agent-release.yml` baut dann die .exe und
legt das Release `pcagent-v<Version>` an. Spätestens eine Stunde später haben sich alle
installierten .exe aktualisiert. Unter *Actions → PC Agent Release → Run workflow*
lässt sich der Build auch von Hand starten.

Alternativ lokal bauen und hochladen (GitHub CLI nötig, einmalig `gh auth login`):
```powershell
powershell -ExecutionPolicy Bypass -File build.ps1 -Release
```

> Hinweis: Versionen bis 1.3.1 haben das Update nicht gefunden (GitHub benennt die Datei
> beim Hochladen in `HA.PC.Agent.exe` um) bzw. konnten Quelltext-Installationen nicht
> aktualisieren. Diese **einmalig** von Hand ersetzen (neue .exe laden bzw. Installer erneut
> ausführen); ab 1.4.0 aktualisiert sich der Agent selbst.
>
> 1.4.0 und 1.4.3 tauschen die .exe zwar aus, die neue startet danach aber mit der Meldung
> „Failed to load Python DLL … python312.dll“ (sie erbte interne Variablen der alten .exe). Ab 1.4.4
> behoben. Wer die Meldung sieht: wegklicken und den Agent einmal von Hand starten – oder 1.4.4
> direkt vom Release laden.

## Variante B – aus dem Quelltext starten (Windows)
1. `powershell -ExecutionPolicy Bypass -File install.ps1`
2. Starten: `& ".\venv\Scripts\pythonw.exe" ".\agent.py"`

## Raspberry Pi / Debian – ein Befehl (direkt aus GitHub)
Auf dem Pi ein Terminal öffnen und einfügen:
```bash
curl -fsSL https://raw.githubusercontent.com/Devilwitha/HAaddons/main/pc_agent/install_pi.sh | bash
```
Das installiert alles Nötige, fragt die Home-Assistant-Zugangsdaten ab (MQTT
Host/Benutzer/Passwort, Gerätename) und richtet den Agent als Autostart-Dienst
ein (`systemctl --user … ha-pc-agent`, läuft auch headless beim Booten).
Denselben Befehl erneut ausführen = aktualisieren. Auf einem Pi ohne Bildschirm
funktionieren Sensoren und Energie-Befehle; Screenshots brauchen eine laufende
Desktop-Sitzung.

## Linux (Steam Deck / SteamOS, Bazzite, …)
Am besten im **Desktop-Modus** einrichten (dort gibt es Fenster und Tray).
1. Ordner `pc_agent` auf das Gerät kopieren, Terminal im Ordner öffnen.
2. `bash install_linux.sh` (legt eine venv an und installiert alles).
   - Für dauerhaften Autostart als Hintergrunddienst: `bash install_linux.sh --service`.
3. Starten / Einstellungen öffnen: `./venv/bin/python agent.py`

Was wofür genutzt wird (fehlt ein Werkzeug, wird die Funktion einfach ausgeblendet):
- **Screenshots:** KDE `spectacle` (Wayland+X11), sonst `grim` (Wayland),
  `gnome-screenshot`/`scrot`/`maim` (X11). *SteamOS bringt spectacle mit.*
- **Lautstärke/Mikrofon:** `wpctl` (PipeWire) oder `pactl`. *Auf SteamOS/Bazzite vorhanden.*
- **Medientasten:** `playerctl` (ggf. nachinstallieren).
- **Energie:** `systemctl` / `loginctl` (Standard).
- **Aktives Fenster:** nur unter X11 bzw. mit `xdotool`/`kdotool` (unter reinem Wayland nicht ermittelbar).
- **Steam-Spiele:** erkennt native und Flatpak-Steam automatisch.

Autostart unter Linux ist ein Eintrag in `~/.config/autostart` (Desktop-Modus)
bzw. der `--service`-Dienst (`systemctl --user … ha-pc-agent`), der auch im
Spielemodus weiterläuft.

> SteamOS ist schreibgeschützt – die venv im Benutzerordner ist davon nicht
> betroffen. Fehlende Zusatzwerkzeuge per `pacman`/Flatpak/Homebrew (Bazzite)
> nachrüsten, falls du die jeweilige Funktion brauchst.

## Voraussetzungen
- Windows **oder** Linux. Für den Windows-Build (Variante A) Python 3 (python.org,
  „Add to PATH“). Unter Linux genügt `python3` + `python3-venv` (für das Fenster
  zusätzlich `python3-tk`).
- Ein MQTT-Broker, den HA nutzt. Das **Mosquitto-Add-on** reicht; als MQTT-Benutzer
  und -Passwort funktioniert dein normaler Home-Assistant-Login.

In Home Assistant erscheint das Gerät automatisch unter
**Einstellungen → Geräte & Dienste → MQTT**. Eine fertige Dashboard-Karte liegt in
[home_assistant/dashboard_card.yaml](home_assistant/dashboard_card.yaml).

## Wo liegen die Einstellungen?
- Windows: `%APPDATA%\HA-PC-Agent\config.json`
- Linux: `~/.config/ha-pc-agent/config.json`

Dort liegen auch `agent.log` und `crash.log` (Tray-Menü → „Protokolle öffnen“). Die Werte
änderst du am besten im Fenster, nicht von Hand.

## Fehlende Pakete
Die .exe bringt alles mit. Bei einer Installation aus dem Quelltext prüft der Agent beim
Start, ob alle Pakete aus `requirements.txt` vorhanden sind, und installiert fehlende selbst
per `pip` (fehlt pip, vorher `ensurepip`). Das steht dann in `agent.log` („Pakete: …“).

## Wenn der Agent abstürzt
- `crash.log` enthält bei einem harten Absturz die Stelle im Programm (alle Threads), `agent.log`
  alle sonstigen Fehler. Beide Dateien bitte bei einer Fehlermeldung mitschicken.
- Kann das Fenster nicht starten, erscheint eine Meldung; der Agent läuft dann ohne Fenster weiter.
- Macht die Programm-Erfassung Probleme, startet der Agent ohne sie (Eintrag in `agent.log`);
  abschalten im Fenster unter „Programme & Spielzeit“ oder in der `config.json` mit
  `"app_tracking": {"enabled": false}`.

## Sicherheit
- Der Agent kann deinen PC herunterfahren/neustarten und überträgt Bildschirmfotos
  in dein HA. Gib HA-Zugriff nur Personen, denen du das erlauben willst.
- Screenshots sind nicht „retained“, bleiben also nicht im Broker liegen.
- Screenshots jederzeit pausierbar – im Fenster, im Tray-Menü oder aus HA.
- Ohne „Herunterfahren … erlauben“ werden keine Abschalt-Knöpfe angelegt.
- Entfernen: Autostart abwählen (Windows: oder `uninstall.ps1`; Linux-Dienst:
  `systemctl --user disable --now ha-pc-agent`), Programm beenden, in HA das Gerät löschen.

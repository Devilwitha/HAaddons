# Änderungen

## 1.2.0

- Neu: Karte „Drohnen Tools“ und Sensoren für die selbst gebauten Web-Apps (Betaflight, ESC Configurator):
  installierte Version, wann sie zuletzt aktualisiert wurde, letzte nächtliche Update-Prüfung mit Ergebnis,
  Hinweis „Update steht aus“ und ein Problem-Sensor, wenn das automatische Update fehlschlägt.
  Braucht den Agenten ab 1.2.0

## 1.1.2

- Fehler behoben: Das Add-on bekam kein Supervisor-Token (s6-overlay leerte die Umgebung). Darum legte es weder MQTT- noch REST-Sensoren an

## 1.1.1

- Seitenleiste: Balken sind leer, solange noch keine Daten da sind (vorher voll)

## 1.1.0

- Webseite: Benutzer online und gesamt, Forenbeiträge und -themen (gesamt und letzte 7 Tage), die drei letzten Forenbeiträge mit Link, Platzbedarf der Webseite auf der Festplatte nach Ordnern
- Braucht den Agenten ab 1.1.0 mit Abschnitt `[website]` in der INI

## 1.0.0

- Erste Version: CPU, RAM, Laufwerke, Laufzeit, Netzwerk, Ollama, Dienste-Checks, Top-Prozesse
- Seitenleiste „Server“, MQTT-Gerät mit Knöpfen oder REST-Sensoren, Befehle per `hassio.addon_stdin`
- Befehle: Server neu starten (mit Vorlauf), Neustart abbrechen, Bollisoft-Server neu starten, Ollama-Modelle entladen

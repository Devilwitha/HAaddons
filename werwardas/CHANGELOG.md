# Changelog

## 0.3.2
- Aktuelles Basis-Image (Alpine 3.23 statt 3.21, das seit 11/2026 keine Sicherheitsupdates mehr bekommt).

## 0.3.1
- Umzug in das Repository HAaddons von BolliSoft. Der Programmcode kommt jetzt aus `werwardas-apps/pi`.
- Standard-Adresse des Ollama-Add-ons an die neue Repository-Kennung angepasst (`http://ac854b7e-ollama:11434`).
- Wer das Add-on aus dem alten Repository `werwardas` installiert hat: dort deinstallieren und hier neu installieren
  (Konfiguration vorher notieren; in `ollama_servers` die Adresse `…-ollama:11434` auf `ac854b7e-ollama` ändern).

## 0.3.0
- Bewertung wird wiederverwendet, wenn sich das Intervall-Foto nicht verändert hat.

# Änderungen

## 0.3.3

- Weniger Last: Die Oberfläche fragt alle 15 Sekunden den Status ab, dabei wurde jedes Mal das komplette
  `claude`-Programm gestartet (`claude auth status`). Das Ergebnis gilt jetzt 60 Sekunden, mehrere offene Fenster
  teilen sich einen Aufruf; An- und Abmelden fragen sofort neu ab
- Verlauf, Sitzungsliste und Bilder aus dem Verlauf werden außerhalb der Ereignisschleife gelesen: Ein großer Verlauf
  hält die laufende Antwort nicht mehr an. Titel der Sitzungen werden gemerkt (Liste beim zweiten Öffnen sofort da)
- Das Add-on-Protokoll enthält nicht mehr jede einzelne HTTP-Anfrage

## 0.3.2

- Bilder anhängen in der Android-App von Home Assistant: Versionen vor 2026.11 geben bei einer Auswahl mit mehreren
  erlaubten Bildern gar keine Datei an die Seite weiter (auch nicht bei nur einem gewählten Foto). In diesen
  App-Versionen wählt man jetzt ein Bild pro Auswahl – für weitere Bilder einfach nochmal auf die Büroklammer tippen
- Öffnen und Ergebnis der Bildauswahl stehen im Protokoll des Add-ons („Browser: Bildauswahl …“)

## 0.3.1

- Bilder vom Handy kommen jetzt an:
  - Eine Nachricht, die direkt nach der Rückkehr aus Galerie oder Kamera gesendet wurde, ging verloren (die
    Verbindung war in der Zwischenzeit abgerissen). Nachrichten warten jetzt, bis die Verbindung wieder steht, und die
    Seite verbindet sich beim Zurückkommen sofort neu
  - Fotos ohne Dateityp oder Endung (manche Android-Galerien) wurden stillschweigend verworfen
  - HEIC-Fotos wandelt der Browser in JPEG um, wenn er kann (Safari/iPhone); sonst erscheint ein Hinweis
  - Beendet das Handy die Seite im Hintergrund, sind Text und schon hochgeladene Bilder nach dem Neuladen noch da
  - Auswahlfeld nicht mehr ganz ausgeblendet – manche WebViews (HA-App) öffnen die Auswahl sonst nicht
- Abgelehnte Bilder stehen mit Grund im Protokoll des Add-ons

## 0.3.0

- Bilder anhängen: Büroklammer (am Handy auch Kamera), Einfügen mit Strg+V oder Ziehen und Ablegen, bis zu 10
  Bilder pro Nachricht. Claude bekommt eine auf 1568 Pixel verkleinerte Fassung, das Original liegt unter
  `/share/claude/uploads/` und kann weiterverwendet werden (z. B. als Dashboard-Hintergrund)
- Bilder erscheinen auch im Verlauf, Großansicht per Antippen
- Nach Updates lädt die Oberfläche immer die neuen Skripte (kein veralteter Stand aus dem Cache der HA-App)

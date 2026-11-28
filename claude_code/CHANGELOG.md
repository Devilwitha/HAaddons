# Änderungen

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

# Installation und sichere Updates

Für Windows 11 steht **Tourenbuch light** als eigenständiges ZIP-Paket bereit. Du musst weder Python noch Node.js oder einen Datenbankserver installieren.

## Installation unter Windows 11

1. Öffne [GitHub Releases](https://github.com/xtough/tblight/releases) und lade das aktuelle Archiv `tblight-vX.Y.Z-win64.zip` herunter (optional zusammen mit der zugehörigen Prüfsummendatei `.sha256`).
2. Entpacke das Archiv in einen beliebigen Ordner, zum Beispiel `C:\Tools\tblight\`.
3. Klicke im entpackten Ordner doppelt auf **`tblight.cmd`**.

### Hinweis zu Windows SmartScreen beim ersten Start

Da aus dem Internet heruntergeladene Archive von Windows markiert werden, erscheint beim ersten Start von `tblight.cmd` möglicherweise ein einmaliger **Windows-Defender-SmartScreen**-Hinweis:

1. Klicke auf **Weitere Informationen**.
2. Klicke auf **Trotzdem ausführen**.

Die enthaltene Python-Laufzeitumgebung (`runtime\python.exe`) ist das offizielle, von der Python Software Foundation digital signierte Windows-Paket.

### Was beim Start automatisch passiert

- Beim allerersten Start legt `tblight.cmd` automatisch eine frische, leere SQLite-Datenbank an.
- Der lokale Webserver startet auf `http://127.0.0.1:8000` (ausschließlich lokal auf deinem Rechner, daher ohne Windows-Firewall-Abfrage).
- Sobald der Server bereit ist, öffnet sich automatisch dein Standardbrowser.

### Beenden und erneutes Öffnen

- **Lass das Konsolenfenster geöffnet**, solange du Tourenbuch light verwendest.
- Zum sauberen Beenden schließe einfach das Konsolenfenster oder drücke `Strg+C`.
- Wenn du `tblight.cmd` erneut doppelklickst, während Tourenbuch light bereits läuft, erkennt der Starter die laufende Instanz und öffnet lediglich einen neuen Browser-Tab.

## Wo dein Klettertagebuch gespeichert wird

Das Release-Archiv enthält niemals eine vorangelegte Datei `TB6.sqlite`. Beim Entpacken einer neueren Version werden deine persönlichen Daten daher niemals überschrieben.

Tourenbuch light ermittelt den Speicherort der Datenbank in dieser Reihenfolge:

1. **Explizite Angabe**: Per Kommandozeilenoption `--db <Pfad>` oder Umgebungsvariable `TB_DB_PATH` (bricht bei nicht vorhandener Datei sofort ab, damit Tippfehler keine leeren Dateien erzeugen).
2. **Portabler Modus**: Liegt eine Datei `TB6.sqlite` direkt neben `tblight.cmd`, wird genau diese Datei verwendet — praktisch etwa für USB-Sticks oder eigenständige Ordner.
3. **Standard-Speicherort (update-sicher)**:

   ```text
   %LOCALAPPDATA%\TourenbuchLight\TB6.sqlite
   ```

   Dieser Ordner liegt außerhalb von OneDrive-synchronisierten Dokumentenordnern und wird bei künftigen Updates automatisch weiterverwendet.

## Auf eine neue Version aktualisieren

Wenn du den Standard-Speicherort `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` nutzt:

1. Erstelle vorab eine Sicherung im Reiter **Datenbank** (vor jedem Update empfohlen).
2. Beende das laufende `tblight.cmd`-Fenster.
3. Lade das neue Archiv `tblight-vX.Y.Z-win64.zip` herunter und entpacke es in einen neuen Ordner (oder ersetze den bisherigen Ordner).
4. Starte `tblight.cmd` per Doppelklick — dein bisheriges Klettertagebuch steht sofort wieder bereit.

Im **portablen Modus** kopiere deine Datei `TB6.sqlite` vor dem Start neben die neue `tblight.cmd`.

## Nächste Schritte

Weiter geht es in [Erste Schritte](./erste-schritte.md), um dich als Logbuch-Inhaber einzurichten und optional einen Starterkatalog zu importieren.

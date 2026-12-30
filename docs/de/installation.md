# Installation und sichere Updates

**Tourenbuch light** steht als eigenständiges Desktop-Paket für **Windows 11**, **macOS** (Apple Silicon und Intel) sowie **Linux** (`x86_64`) bereit. Du musst weder Python noch Node.js oder einen Datenbankserver installieren.

## Installation unter Windows 11

1. Öffne [GitHub Releases](https://github.com/xtough/tblight/releases) und lade das aktuelle Archiv `tblight-vX.Y.Z-win64.zip` herunter (optional zusammen mit der zugehörigen Prüfsummendatei `.sha256`).
2. Entpacke das Archiv in einen beliebigen Ordner, zum Beispiel `C:\Tools\tblight\`.
3. Klicke im entpackten Ordner doppelt auf **`tblight.cmd`**.

### Hinweis zu Windows SmartScreen beim ersten Start

Da aus dem Internet heruntergeladene Archive von Windows markiert werden, erscheint beim ersten Start von `tblight.cmd` möglicherweise ein einmaliger **Windows-Defender-SmartScreen**-Hinweis:

1. Klicke auf **Weitere Informationen**.
2. Klicke auf **Trotzdem ausführen**.

Die enthaltene Python-Laufzeitumgebung (`runtime\python.exe`) ist das offizielle, von der Python Software Foundation digital signierte Windows-Paket.

## Installation unter macOS (Apple Silicon und Intel)

Der empfohlene Weg unter macOS ist das Einzeilen-Installationsskript. Es lädt das passende Release-Archiv per `curl` herunter (ohne Browser-Quarantäne), prüft die SHA-256-Prüfsumme und legt einen direkt anklickbaren Starter in deinem Ordner `Applications` an:

1. Öffne das **Terminal** und führe aus:

   ```sh
   curl -fsSL https://github.com/xtough/tblight/releases/latest/download/install.sh | sh
   ```

2. Starte Tourenbuch light anschließend entweder per:
   - Doppelklick auf **`~/Applications/Tourenbuch light.command`** im Finder oder
   - Eingabe von **`tblight`** im Terminal (sofern `~/.local/bin` im `PATH` liegt, sonst `~/.local/bin/tblight`).

### Manueller Archiv-Download unter macOS

Wenn du `tblight-vX.Y.Z-macos-arm64.tar.gz` (Apple Silicon) oder `tblight-vX.Y.Z-macos-x64.tar.gz` (Intel) manuell im Browser herunterlädst, versieht macOS die entpackten Binärdateien mit dem Attribut `com.apple.quarantine`. Entferne es einmalig vor dem Start von `./tblight`:

```sh
xattr -dr com.apple.quarantine ./tblight-vX.Y.Z-macos-arm64
cd tblight-vX.Y.Z-macos-arm64
./tblight
```

## Installation unter Linux (`x86_64`)

Die vorgefertigten Linux-Pakete unterstützen gängige `glibc`-basierte Desktop-Distributionen (Ubuntu, Debian, Fedora, Arch, openSUSE).

1. Führe im Terminal das Einzeilen-Installationsskript aus:

   ```sh
   curl -fsSL https://github.com/xtough/tblight/releases/latest/download/install.sh | sh
   ```

2. Starte Tourenbuch light anschließend mit **`tblight`** (oder `~/.local/bin/tblight`).

Alternativ kannst du `tblight-vX.Y.Z-linux-x64.tar.gz` direkt von [GitHub Releases](https://github.com/xtough/tblight/releases) herunterladen, mit `tar -xzf tblight-vX.Y.Z-linux-x64.tar.gz` entpacken und im entpackten Ordner `./tblight` ausführen.

## Was beim Start automatisch passiert

- Beim allerersten Start legt Tourenbuch light automatisch eine frische, leere SQLite-Datenbank an.
- Der lokale Webserver startet auf `http://127.0.0.1:8000` (ausschließlich lokal auf deinem Rechner, daher ohne Firewall-Abfrage).
- Sobald der Server bereit ist, öffnet sich automatisch dein Standardbrowser.

### Beenden und erneutes Öffnen

- **Lass das Konsolen- bzw. Terminalfenster geöffnet**, solange du Tourenbuch light verwendest.
- Zum sauberen Beenden schließe einfach das Fenster oder drücke `Strg+C`.
- Wenn du Tourenbuch light erneut startest, während es bereits läuft, erkennt der Starter die laufende Instanz und öffnet lediglich einen neuen Browser-Tab.

## Wo dein Klettertagebuch gespeichert wird

Release-Archive enthalten niemals eine vorangelegte Datei `TB6.sqlite`. Beim Installieren oder Entpacken einer neueren Version werden deine persönlichen Daten daher niemals überschrieben.

Tourenbuch light ermittelt den Speicherort der Datenbank in dieser Reihenfolge:

1. **Explizite Angabe**: Per Kommandozeilenoption `--db <Pfad>` oder Umgebungsvariable `TB_DB_PATH` (bricht bei nicht vorhandener Datei sofort ab, damit Tippfehler keine leeren Dateien erzeugen).
2. **Portabler Modus**: Liegt eine Datei `TB6.sqlite` direkt neben `tblight.cmd` (Windows) bzw. `tblight` (macOS/Linux), wird genau diese Datei verwendet — praktisch etwa für USB-Sticks oder eigenständige Ordner.
3. **Standard-Speicherort (update-sicher)**:

   | Betriebssystem | Standard-Datenbankpfad |
   | --- | --- |
   | **Windows 11** | `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` (außerhalb OneDrive-synchronisierter Dokumentenordner) |
   | **macOS** | `~/Library/Application Support/TourenbuchLight/TB6.sqlite` |
   | **Linux** | `~/.local/share/tourenbuch-light/TB6.sqlite` (oder `$XDG_DATA_HOME/tourenbuch-light/TB6.sqlite`) |

## Auf eine neue Version aktualisieren

Erstelle vorab eine Sicherung im Reiter **Datenbank** (vor jedem Update empfohlen), beende das laufende Serverfenster und aktualisiere anschließend:

- **Windows 11**: Lade das neue Archiv `tblight-vX.Y.Z-win64.zip` herunter, entpacke es in einen neuen Ordner (oder ersetze den bisherigen Ordner) und starte `tblight.cmd` per Doppelklick. Im **portablen Modus** kopiere deine Datei `TB6.sqlite` vorher neben die neue `tblight.cmd`.
- **macOS und Linux**: Führe denselben Installationsbefehl einfach erneut aus:

  ```sh
  curl -fsSL https://github.com/xtough/tblight/releases/latest/download/install.sh | sh
  ```

  Das Skript prüft die neue SHA-256-Prüfsumme, ersetzt den Programmordner sauber (eine vorhandene portable `TB6.sqlite` bleibt dabei erhalten) und öffnet beim nächsten Start sofort dein bestehendes Klettertagebuch.

## Nächste Schritte

Weiter geht es in [Erste Schritte](./erste-schritte.md), um dich als Logbuch-Inhaber einzurichten und optional einen Starterkatalog zu importieren.

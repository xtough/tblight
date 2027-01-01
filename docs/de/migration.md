# Umstieg von Tourenbuch VI

Wenn du dein Klettertagebuch neu beginnst, kannst du diese Seite überspringen. Diese Anleitung richtet sich ausschließlich an bestehende Nutzer von **Tourenbuch VI** (2012), die eine vorhandene Sicherung nach Tourenbuch light übernehmen möchten.

## Voraussetzungen

- **Firebird-2.1.7-Serverpaket** auf deinem Windows-Rechner installiert und gestartet:
  - Lade **`Firebird-2.1.7.18553_0_x64.exe`** (*64-bit Classic & Superserver — Windows-Installationsprogramm*) von [firebirdsql.org/en/firebird-2-1](https://firebirdsql.org/en/firebird-2-1/) herunter (*Downloads -> Server Packages -> Discontinued Versions -> Firebird 2.1*).
  - **Warum das vollständige Serverpaket nötig ist**: Die Migration benötigt alle drei enthaltenen Bestandteile — den laufenden **Firebird-2.1-Serverdienst** (Standard: **Superserver** auf `localhost:3050`), **`gbak.exe`** (zum Wiederherstellen der `.fbk.zip`) sowie **`isql.exe`** (zum Auslesen der Tabellen und Prüfen der Datenübereinstimmung). `gbak` allein reicht nicht aus, und das separate **Embedded-ZIP** (`*_embed.zip`) enthält weder `gbak`/`isql` noch einen Serverdienst.
  - **Getesteter Migrationsweg**: Firebird **2.1.7 unter Windows**. Hinweise zu historischen Versionen und ungetesteten Plattformen stehen unten.
- Deine Tourenbuch-VI-Sicherung (üblicherweise `TB Sicherung JJJJMMTT_SSMM.fbk.zip` oder eine bereits wiederhergestellte Datei `TB6DATENBANK.FDB`).
- Ein [Programmpaket von Tourenbuch light](./installation.md): `tblight.cmd` unter Windows oder `tblight` unter macOS/Linux.

### Kompatibilität und ungetestete Plattformen

- **macOS/Linux**: Firebird-2.1-Server und Werkzeuge könnten auch hier funktionieren, die Migration wurde auf diesen Plattformen aber **noch nie getestet**. Beiträge und Bestätigungen sind willkommen! Die Unterstützung der normalen Tourenbuch-light-Anwendung bestätigt nicht die Firebird-Migration. Verwende ein kompatibles Firebird-2.1-Paket von derselben Downloadseite; historische Programme laufen möglicherweise nicht auf deinem modernen Betriebssystem oder deiner Architektur (insbesondere Apple Silicon). Ersetze Firebird 2.1 nicht allein wegen einer einfacheren Installation durch einen neueren Server.
- **Ursprüngliche Firebird-1.5-Grundlage**: Tourenbuch VI basierte laut den [technischen Grundlagen des Autors](http://www.gipfelbuch.de/tourenbuch/) auf **Firebird Embedded 1.5**. Das Wiederherstellen einer ursprünglichen Sicherung mit Firebird 1.5 könnte möglich sein, wurde hier aber nie getestet. Das bedeutet **nicht**, dass die heutige vollständige Migration damit funktioniert: Export und Prüfung verwenden `TRIM()` (eingeführt in Firebird 2.0), und Firebird 1.5 kann keine im Firebird-2.1-Format ODS 11.1 wiederhergestellte Datenbank öffnen. Verwende für die beschriebene Migration Firebird 2.1.7.
- **Firebird 3, 4 und 5**: Diese können die hier verwendete ODS-11.x-Eingabedatenbank nicht öffnen und sind kein unterstützter Ersatz für Firebird 2.1.

## Firebird-Zugangsdaten

Bei einer unveränderten Firebird-Installation verwenden Wiederherstellung und Migration standardmäßig **Benutzer `SYSDBA`, Passwort `masterkey`** ohne Passwortabfrage. Fragt eine ältere Version von Tourenbuch light nach dem SYSDBA-Passwort, gib `masterkey` ein, sofern du es bei der Firebird-Installation nicht geändert hast. Setze einen abgesicherten Server nicht auf dieses Standardpasswort zurück.

Bei einem geänderten Passwort konfigurierst du vor den folgenden Befehlen **beide Schritte**. Die Wiederherstellung verwendet den ersten nicht leeren Wert aus `ISC_PASSWORD`, danach `ISQL_PASSWORD`; Migration und Prüfung verwenden `TB_FIREBIRD_PASS`. Ersetze den Platzhalter durch dein Installationspasswort (Befehle mit Passwörtern können im Shell-Verlauf verbleiben):

```powershell
# PowerShell
$env:ISC_PASSWORD = "DEIN_SYSDBA_PASSWORT"
$env:TB_FIREBIRD_PASS = $env:ISC_PASSWORD
```

```sh
# macOS/Linux: bash oder zsh
export ISC_PASSWORD='DEIN_SYSDBA_PASSWORT'
export TB_FIREBIRD_PASS="$ISC_PASSWORD"
```

Entferne diese Variablen oder schließe das Terminal nach der Migration. Schlägt die Anmeldung fehl, zeigt der Befehl den Firebird-Fehler und bricht ab; er versucht es nicht erneut und fragt nicht nach einem anderen Passwort.

## Schritt-für-Schritt-Migration mit `tblight.cmd`

Öffne PowerShell oder die Eingabeaufforderung im Ordner von Tourenbuch light und führe folgende Befehle aus:

Die Firebird-Werkzeuge müssen über das `bin`-Verzeichnis im `PATH` erreichbar sein. Werden sie nicht gefunden, kannst du in PowerShell stattdessen ihre Pfade ausdrücklich setzen:

```powershell
$env:TB_GBAK_PATH = "C:/Program Files/Firebird/Firebird_2_1/bin/gbak.exe"
$env:TB_ISQL_PATH = "C:/Program Files/Firebird/Firebird_2_1/bin/isql.exe"
```

Beende vorher eine laufende Instanz von Tourenbuch light und bewahre deine ursprüngliche Sicherung sicher auf. Hast du bereits `TB6DATENBANK.FDB`, überspringe die Wiederherstellung und übergib ihren Pfad an die Migration.

```powershell
# 1. Firebird-Sicherung (.fbk.zip) nach TB6DATENBANK.FDB wiederherstellen
.\tblight.cmd restore-fdb "C:\Pfad\Zur\TB Sicherung 20260613_1207.fbk.zip"

# 2. Firebird -> SQLite migrieren (inklusive vollständiger Treueprüfung vor der Übernahme)
.\tblight.cmd migrate --tbbackup .\TB6DATENBANK.FDB

# 3. Optional: veraltete Desktop-Tabellen auf das schlanke 47-Tabellen-Laufzeitschema bereinigen
.\tblight.cmd clean --in-place
```

## Schritt-für-Schritt-Migration unter macOS/Linux (ungetestet)

Diese Schritte setzen eine funktionierende Firebird-2.1-Installation voraus; die **Firebird-Migration unter POSIX wurde noch nie getestet**.

1. [Installiere Tourenbuch light](./installation.md) und ein kompatibles **vollständiges Firebird-2.1-Serverpaket** mit `gbak` und Firebird-`isql`. Starte den Server nach der Anleitung des Pakets und prüfe, dass er auf `localhost:3050` lauscht. Das eingebettete Paket allein reicht nicht aus.
2. Öffne das Terminal und wechsle in den entpackten Programmordner. Das Firebird-Dienstkonto muss alle übergeordneten Verzeichnisse betreten sowie `TB6DATENBANK.FDB` anlegen, lesen und schreiben können; ein privates Benutzerverzeichnis kann dies verhindern. Richte mit deiner Administration gezielte Zugriffsrechte ein, statt Tourenbuch light als root auszuführen oder das gesamte Benutzerverzeichnis freizugeben. Beende eine laufende Instanz und bewahre die ursprüngliche Sicherung auf.
3. Ermittle die Pfade der **Firebird-2.1**-Werkzeuge. Die folgenden Pfade sind Beispiele und müssen zu deiner Installation passen. Ein gleichnamiges ODBC-Programm `isql` ist nicht geeignet:

   ```sh
   cd "/pfad/zum/entpackten/tblight-ordner"
   export TB_GBAK_PATH='/opt/firebird/bin/gbak'
   export TB_ISQL_PATH='/opt/firebird/bin/isql'
   "$TB_GBAK_PATH" -z
   "$TB_ISQL_PATH" -z
   ```

   Prüfe, dass Firebird 2.1 gemeldet wird; öffnet `isql` eine SQL-Eingabeaufforderung, beende sie mit `QUIT;`. Setze bei Bedarf die oben beschriebenen Variablen für dein geändertes Passwort.
4. Stelle das Archiv wieder her (überspringe dies bei einer bereits wiederhergestellten `.FDB`):

   ```sh
   ./tblight restore-fdb "/pfad/zur/TB Sicherung 20260613_1207.fbk.zip"
   ```

5. Migriere die wiederhergestellte Datenbank. Die vollständige Datenübereinstimmung wird vor der Übernahme automatisch geprüft:

   ```sh
   ./tblight migrate --tbbackup "$PWD/TB6DATENBANK.FDB"
   ```

6. Entferne erst nach erfolgreicher Migration optional die Alttabellen und starte die Anwendung:

   ```sh
   ./tblight clean --in-place
   ./tblight
   ```

Bei Installation über den Einzeilen-Installer kannst du aus einem für Firebird zugänglichen Arbeitsverzeichnis `tblight` (oder `~/.local/bin/tblight`) statt `./tblight` verwenden. Eine erneute Prüfung mit `validate` muss **vor** der Bereinigung erfolgen, da die vollständige Prüfung auch die Alttabellen erwartet.

## Ablauf im Detail

1. `restore-fdb` entpackt die `.fbk`-Datei aus dem ZIP-Archiv, korrigiert alte Zeichensatz-Metadaten in der temporären Sicherung und ruft Firebird 2.1 `gbak` auf, um `TB6DATENBANK.FDB` im aktuellen Arbeitsverzeichnis zu erzeugen.
2. `migrate` überträgt alle Tabellen zunächst in eine Kandidatendatei (`TB6.sqlite.candidate`) und prüft die vollständige Datenübereinstimmung, bevor `TB6.sqlite` übernommen wird. Eine zuvor vorhandene `TB6.sqlite` bleibt als `TB6.sqlite.previous` erhalten.
3. `clean --in-place` entfernt optional die 62 nicht mehr benötigten Alt- und Zwischentabellen aus Tourenbuch VI, verdichtet die Datenbank und legt zuvor automatisch eine `.previous`-Rückfallsicherung an.

## Speicherort der migrierten Datenbank

Im Programmpaket schreibt `migrate` **direkt an den ermittelten aktiven Datenbank-Speicherort**. Du musst normalerweise keine Datenbank nachträglich aus dem Programmordner kopieren. Die Standardpfade sind:

| Plattform | Update-sicherer Datenbank-Speicherort |
| --- | --- |
| Windows | `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` |
| macOS | `~/Library/Application Support/TourenbuchLight/TB6.sqlite` |
| Linux | `~/.local/share/tourenbuch-light/TB6.sqlite` (oder `$XDG_DATA_HOME/tourenbuch-light/TB6.sqlite`) |

- **Portabler Modus**: Existiert bereits `TB6.sqlite` neben `tblight.cmd` oder `tblight`, hat diese Datei Vorrang vor dem Benutzer-Datenverzeichnis.
- **Expliziter Speicherort**: Setze `TB_DB_PATH` vor Migration, Bereinigung und Start auf einen absoluten Pfad, damit alle Schritte dieselbe Zieldatenbank verwenden. Das technische Migrationsskript bietet außerdem `--accepted-db`/`--candidate-db`; diese Optionen allein konfigurieren weder die anschließende Bereinigung noch den Anwendungsstart.
- **Anderer Rechner oder Speicherort**: Kopiere die übernommene `TB6.sqlite` bei beendeter Anwendung an dessen aktiven Speicherort oder stelle sie im Reiter **Datenbank** wieder her. Bewahre die Rückfallsicherungen auf.

Sobald deine migrierte `TB6.sqlite` im Einsatz ist, kannst du Firebird 2.1 beenden oder vollständig deinstallieren — im täglichen Betrieb wird es nicht mehr benötigt.

## Technische Migrationsreferenz

Für Migrationen direkt aus einem Quelltext-Checkout, Firebird-Umgebungsvariablen (`TBBACKUP`, `TB_FIREBIRD_*`, `TB_ISQL_PATH`), Details zur Treueprüfung und plattformübergreifende Verifikation siehe [MIGRATION.md auf GitHub](https://github.com/xtough/tblight/blob/main/MIGRATION.md).

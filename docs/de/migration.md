# Umstieg von Tourenbuch VI

Wenn du dein Klettertagebuch neu beginnst, kannst du diese Seite überspringen. Diese Anleitung richtet sich ausschließlich an bestehende Nutzer von **Tourenbuch VI** (2012), die eine vorhandene Sicherung nach Tourenbuch light übernehmen möchten.

## Voraussetzungen

- **Firebird-2.1.7-Serverpaket** auf deinem Windows-Rechner installiert und gestartet:
  - Lade **`Firebird-2.1.7.18553_0_x64.exe`** (*64-bit Classic & Superserver — Windows-Installationsprogramm*) von [firebirdsql.org/en/firebird-2-1](https://firebirdsql.org/en/firebird-2-1/) herunter (*Downloads -> Server Packages -> Discontinued Versions -> Firebird 2.1*).
  - **Warum das vollständige Serverpaket nötig ist**: Die Migration benötigt alle drei enthaltenen Bestandteile — den laufenden **Firebird-2.1-Serverdienst** (Standard: **Superserver** auf `localhost:3050`), **`gbak.exe`** (zum Wiederherstellen der `.fbk.zip`) sowie **`isql.exe`** (zum Auslesen der Tabellen und Prüfen der Datenübereinstimmung). `gbak` allein reicht nicht aus, und das separate **Embedded-ZIP** (`*_embed.zip`) enthält weder `gbak`/`isql` noch einen Serverdienst.
  - **Versionshinweis**: Tourenbuch-VI-Datenbanken nutzen das Firebird-2.1-Format (ODS 11.1). Ältere Versionen (wie Firebird 1.5) sowie neuere Versionen (Firebird 3, 4 oder 5) sind inkompatibel; ausschließlich **Firebird 2.1 (2.1.7)** ist getestet und unterstützt.
- Deine Tourenbuch-VI-Sicherung (üblicherweise `TB Sicherung JJJJMMTT_SSMM.fbk.zip` oder eine bereits wiederhergestellte Datei `TB6DATENBANK.FDB`).
- Der entpackte Windows-11-Programmordner von Tourenbuch light mit `tblight.cmd`.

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

```powershell
# 1. Firebird-Sicherung (.fbk.zip) nach TB6DATENBANK.FDB wiederherstellen
.\tblight.cmd restore-fdb "C:\Pfad\Zur\TB Sicherung 20260613_1207.fbk.zip"

# 2. Firebird -> SQLite migrieren (inklusive vollständiger Treueprüfung vor der Übernahme)
.\tblight.cmd migrate --tbbackup .\TB6DATENBANK.FDB

# 3. Optional: veraltete Desktop-Tabellen auf das schlanke 47-Tabellen-Laufzeitschema bereinigen
.\tblight.cmd clean --in-place
```

### Ablauf im Detail

1. `restore-fdb` entpackt die `.fbk`-Datei aus dem ZIP-Archiv und ruft Firebird 2.1 `gbak` mit den passenden Zeichensatz-Optionen auf, um `TB6DATENBANK.FDB` zu erzeugen.
2. `migrate` überträgt alle Tabellen zunächst in eine Kandidatendatei (`TB6.sqlite.candidate`) und prüft die vollständige Datenübereinstimmung, bevor `TB6.sqlite` übernommen wird. Eine zuvor vorhandene `TB6.sqlite` bleibt als `TB6.sqlite.previous` erhalten.
3. `clean --in-place` entfernt optional die 62 nicht mehr benötigten Alt- und Zwischentabellen aus Tourenbuch VI, verdichtet die Datenbank und legt zuvor automatisch eine `.previous`-Rückfallsicherung an.

## Migrierte Datenbank am Zielort ablegen

- **Update-sicherer Standard-Speicherort**: Kopiere die erzeugte `TB6.sqlite` nach `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` (oder lade sie nach dem Start von `tblight.cmd` direkt über den Reiter **Datenbank** hoch).
- **Portabler Modus**: Belasse `TB6.sqlite` einfach direkt neben `tblight.cmd` — Tourenbuch light erkennt die Datei beim Start automatisch.

Sobald deine migrierte `TB6.sqlite` im Einsatz ist, kannst du Firebird 2.1 beenden oder vollständig deinstallieren — im täglichen Betrieb wird es nicht mehr benötigt.

## Technische Migrationsreferenz

Für Migrationen direkt aus einem Quelltext-Checkout, Firebird-Umgebungsvariablen (`TBBACKUP`, `TB_FIREBIRD_*`, `TB_ISQL_PATH`), Details zur Treueprüfung und plattformübergreifende Verifikation siehe [MIGRATION.md auf GitHub](https://github.com/xtough/tblight/blob/main/MIGRATION.md).

# Umstieg von Tourenbuch VI

Wenn du dein Klettertagebuch neu beginnst, kannst du diese Seite überspringen. Diese Anleitung richtet sich ausschließlich an bestehende Nutzer von **Tourenbuch VI** (2012), die eine vorhandene Sicherung nach Tourenbuch light übernehmen möchten.

## Voraussetzungen

- **Firebird 2.1** auf deinem Windows-Rechner (insbesondere die Werkzeuge `gbak` und `isql`).
  - **Wichtig**: Tourenbuch-VI-Datenbanken benötigen zwingend **Firebird 2.1**. Neuere Versionen (Firebird 3, 4 oder 5) verwenden inkompatible Datenbankformate und können Tourenbuch-VI-Sicherungen nicht verarbeiten.
- Deine Tourenbuch-VI-Sicherung (üblicherweise `TB Sicherung JJJJMMTT_SSMM.fbk.zip` oder eine bereits wiederhergestellte Datei `TB6DATENBANK.FDB`).
- Der entpackte Windows-11-Programmordner von Tourenbuch light mit `tblight.cmd`.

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

Sobald deine migrierte `TB6.sqlite` im Einsatz ist, wird Firebird 2.1 im täglichen Betrieb nicht mehr benötigt.

## Technische Migrationsreferenz

Für Migrationen direkt aus einem Quelltext-Checkout, Firebird-Umgebungsvariablen (`TBBACKUP`, `TB_FIREBIRD_*`, `TB_ISQL_PATH`), Details zur Treueprüfung und plattformübergreifende Verifikation siehe [MIGRATION.md auf GitHub](https://github.com/xtough/tblight/blob/main/MIGRATION.md).

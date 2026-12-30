# Sicherung, Wiederherstellung und Katalogpakete

Im Reiter **Datenbank** sicherst du dein gesamtes SQLite-Klettertagebuch mit einem Klick, stellst frühere Sicherungen geprüft wieder her und importierst Katalogpakete, ohne deine persönlichen Begehungen anzutasten.

![Datenbankansicht mit aktiver Datenbank, Sicherung und Katalogimport](../assets/de/datenbank.png)

## Status der aktiven Datenbank

Die obere Karte zeigt Dateiname, Größe, Änderungszeitpunkt, Tabellenanzahl, Inhaltsübersicht (Gebiete, Gipfel, Wege, Begehungen), den aktiven **Logbuch-Inhaber** (mit direktem Einrichtungslink, falls noch nicht gesetzt) sowie den Zustand der automatischen Rückfallsicherung (`.previous`).

## Online-Sicherung erstellen

Du kannst jederzeit eine konsistente Sicherung herunterladen — auch während Tourenbuch light aktiv genutzt wird:

- **Als `.sqlite.zip` sichern (empfohlen)**: Verpackt eine konsistente Online-Sicherung zusammen mit einer `manifest.json` und SHA-256-Prüfsumme.
- **Als `.sqlite` sichern**: Lädt direkt eine eigenständige SQLite-Datei herunter.

Beide Formate enthalten sowohl den kompletten Katalog als auch alle persönlichen Begehungen, Seilschaften, Personen und Tagesnotizen.

## Vollständige Datenbank wiederherstellen

Die Wiederherstellung ersetzt die **gesamte** aktive Datenbank (Katalog und alle persönlichen Einträge) durch eine hochgeladene `.sqlite`- oder `.sqlite.zip`-Sicherung:

1. Wähle im Abschnitt **Datenbank wiederherstellen** deine Sicherungsdatei aus.
2. Prüfe und bestätige den ausdrücklichen Sicherheitsdialog.
3. Tourenbuch light prüft vor dem Ersetzen die Prüfsumme (bei ZIP-Archiven), die SQLite-Integrität, alle Fremdschlüssel sowie die Schema-Bedingungen.
4. Deine bisherige Datenbank wird zuvor automatisch als `TB6.sqlite.previous` direkt neben `TB6.sqlite` gesichert; anschließend aktualisieren sich alle Ansichten sofort.

## Katalogpakete importieren

Der Katalogimport arbeitet **ergänzend**: Er übernimmt Regionen, Gebiete, Gipfelgruppen, Gipfel, Wege und Mehrseillängen-Angaben aus einer `.tblight.json`- oder `.tblight.zip`-Datei, während deine persönlichen Begehungen, Seilschaften, Personen und eigenen Notizen unverändert bleiben.

1. Wähle im Abschnitt **Katalogpaket importieren** eine `.tblight.zip`- oder `.tblight.json`-Datei aus.
2. Bestimme den Konfliktmodus für Einträge, die lokal bereits existieren:
   - **Fehlende ergänzen (Standard)**: Fügt neue Katalogeinträge hinzu und ergänzt bei vorhandenen Einträgen nur leere Metadatenfelder.
   - **Nur hinzufügen**: Legt ausschließlich neue Katalogeinträge an und lässt bestehende Einträge vollständig unverändert.
   - **Metadaten aktualisieren**: Fügt neue Einträge hinzu und aktualisiert Katalog-Metadaten vorhandener Einträge (persönliche Begehungen und eigene Notizen bleiben weiterhin geschützt).
3. Klicke auf **Vorschau prüfen**, um einen schreibgeschützten Probelauf mit Zählwerten und eventuellen Hinweisen anzuzeigen.
4. Klicke auf **Katalog jetzt importieren**, um die Zusammenführung in einer einzelnen Transaktion nach automatischer `.previous`-Sicherung auszuführen.

> **Quellenangabe**: Das kuratierte Starterkatalogpaket für die *Sächsische Schweiz* enthält Gipfelkoordinaten von [db-sandsteinklettern.gipfelbuch.de](http://db-sandsteinklettern.gipfelbuch.de/) mit freundlicher Nennung von **Jörg Brutscher** und `sandsteinklettern.de`.

## Optionale Kommandozeilenbefehle (`tblight` / `tblight.cmd`)

Fortgeschrittene Nutzer unter Windows, macOS und Linux können Wartungs- und Migrationsbefehle direkt auf der Kommandozeile über die mitgelieferte Laufzeit ausführen — ganz ohne separate Python-Installation (unter Windows `.\tblight.cmd`, unter macOS und Linux `tblight` bzw. `./tblight`):

```sh
# Server auf eigenem Port starten, ohne automatisch den Browser zu öffnen
tblight serve --port 8001 --no-browser

# Online-Sicherung über die Kommandozeile erstellen
tblight backup backup --output ./TB6-backup.sqlite.zip

# Alle verfügbaren Unterbefehle und Optionen anzeigen
tblight --help
tblight serve --help
tblight backup --help
tblight catalog --help
```

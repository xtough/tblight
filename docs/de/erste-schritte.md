# Erste Schritte

Nach dem ersten Start von Tourenbuch light (`tblight.cmd` unter Windows, `Tourenbuch light.command` unter macOS oder `tblight` im Terminal unter macOS/Linux) beginnst du mit einem sauberen, leeren Klettertagebuch. Mit zwei kurzen Schritten schaltest du alle persönlichen Funktionen frei.

## 1. Logbuch-Inhaber einrichten

Persönliche Auswertungen — wie der Filter **Nur meine Begehungen**, die Aufteilung in Vorstieg und Nachstieg, persönliche Gipfelzähler, die Seilpartner-Rangliste und eigene Tagesnotizen — benötigen die Zuordnung, welche Person in der Datenbank du bist.

1. Solange noch kein Inhaber festgelegt ist, führt dich ein ausblendbarer Hinweis am oberen Bildschirmrand direkt in den Reiter **Personen** (du kannst **Personen** auch jederzeit in der oberen Navigationsleiste öffnen).
2. Klicke auf **+ Person**.
3. Trage deinen Vornamen, Nachnamen und optional deinen Spitznamen ein.
4. Bei einer leeren Datenbank ist das Kontrollkästchen **Als Logbuch-Inhaber festlegen** bereits aktiviert. Klicke auf **Speichern**.

Falls du bereits Personen angelegt hast, ohne einen Inhaber festzulegen, wähle deinen Eintrag in der Personenliste aus und klicke im Detailbereich auf **Als Logbuch-Inhaber festlegen**.

Sobald der Inhaber eingerichtet ist, trägt dein Eintrag die Markierung **Ich**, persönliche Filter und Statistiken sind ohne Neuladen sofort aktiv, und der Reiter **Datenbank** zeigt deinen Namen als aktiven Logbuch-Inhaber an.

## 2. Klettergebiete füllen (optionaler Starterkatalog)

Du kannst Länder, Regionen, Gebiete, Gipfel und Wege entweder selbst im Reiter **Gebiete & Wege** anlegen oder sofort mit einem fertigen Katalogpaket starten:

1. Lade ein eigenständiges Katalogpaket (`.tblight.zip`) aus [GitHub Releases](https://github.com/xtough/tblight/releases) herunter — zum Beispiel den Starterkatalog für die *Sächsische Schweiz* mit 13 Gebieten, 1.132 Gipfeln inklusive GPS-Koordinaten und 14.093 Wegen.
2. Öffne in Tourenbuch light den Reiter **Datenbank**.
3. Wähle im Abschnitt **Katalogpaket importieren** die heruntergeladene Datei `.tblight.zip` aus und belasse den Standardmodus **Fehlende ergänzen**.
4. Klicke auf **Vorschau prüfen**, um dir alle geplanten Ergänzungen anzusehen.
5. Klicke auf **Katalog jetzt importieren**, um den Katalog sicher in deine Datenbank zusammenzuführen.

Der Katalogimport arbeitet rein ergänzend: Persönliche Begehungen, Seilschaften, Personen und eigene Notizen bleiben vollständig erhalten, und zuvor wird automatisch eine Rückfallsicherung (`.previous`) angelegt. Details zu allen Konfliktmodi findest du unter [Sicherung, Wiederherstellung und Kataloge](./sicherung-und-kataloge.md).

> **Quellenangabe für Gipfelkoordinaten**: Die Koordinaten im Starterkatalogpaket für die *Sächsische Schweiz* stammen von [db-sandsteinklettern.gipfelbuch.de](http://db-sandsteinklettern.gipfelbuch.de/) mit freundlicher Nennung und Dank an **Jörg Brutscher** und `sandsteinklettern.de`.

## 3. Erste Begehung eintragen

1. Lege deine Kletterpartner im Reiter **Personen** über **+ Person** an (das Kontrollkästchen **Als Logbuch-Inhaber festlegen** bleibt dabei deaktiviert).
2. Öffne **Gebiete & Wege**, wähle einen Weg und klicke im Detailbereich auf **+ Begehung** (alternativ öffne einen Tag unter **Begehungen** und klicke dort auf **+ Begehung**).
3. Wähle Datum, Seilschaftsmitglieder mit ihrer Begehungsart (Vorstieg, Nachstieg, geteilte Führung usw.) sowie Begehungsstil und klicke auf **Speichern**.

## Sprache der Oberfläche wechseln

Tourenbuch light startet automatisch in deiner Browsersprache, sofern Deutsch oder Englisch eingestellt ist (andernfalls auf Deutsch). Über die Schaltfläche **DE | EN** rechts oben im Kopfbereich kannst du jederzeit umschalten; die Wahl wird im Browser gespeichert.

"""
Tourenbuch light — Synthetic Documentation Screenshot Helper

Creates a minimal canonical SQLite database with fictional/historical pioneer
climbers (Oscar Schuster as logbook owner, Oliver Perry-Smith as rope partner)
and public Elbsandstein / Alpine routes so anonymized EN and DE documentation
screenshots can be captured cleanly and reproducibly.

Usage:
  py scripts/capture_doc_screenshots.py --db ./demo.sqlite
  py scripts/capture_doc_screenshots.py --serve --port 8765
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import init_db  # noqa: E402


def build_synthetic_db(target: Path) -> Path:
    """Create a fresh canonical SQLite database populated with synthetic demo data."""
    init_db.init_database(
        target,
        force=True,
        owner=("Oscar", "Schuster", "Oscar"),
    )

    con = sqlite3.connect(target)
    try:
        con.execute("PRAGMA foreign_keys = ON")

        # Second pioneer climber (rope partner)
        con.execute(
            'INSERT INTO "PERSONEN" ("ID", "PERS_GUID", "VORNAME", "NAME", "SPITZNAME", "NOTIZ", "X") '
            "VALUES (2, ?, 'Oliver', 'Perry-Smith', 'OPS', 'Historischer Seilpartner im Elbsandstein.', 'F')",
            (str(uuid.uuid4()),),
        )

        # Regions (use seeded Deutschland country record)
        land_row = con.execute('SELECT ID FROM "LAND" WHERE NKZ = \'D\' LIMIT 1').fetchone()
        land_id = int(land_row[0]) if land_row else 34
        con.execute(
            'INSERT INTO "REGIONEN" ("ID", "REGION", "LAND_ID", "POSNR", "B") '
            "VALUES (1, 'Sächsische Schweiz', ?, 1, 'T'), (2, 'Nördliche Kalkalpen', ?, 2, 'F')",
            (land_id, land_id),
        )

        # Areas
        con.execute(
            'INSERT INTO "GEBIETE" ("ID", "REGION_ID", "GEBIET", "SKALA", "GESTEIN", "POSNR", "Q", "B") VALUES '
            "(1, 1, 'Schrammsteine', 1, 1, 1, 3, 'T'),"
            "(2, 1, 'Rathen', 1, 1, 2, 2, 'T'),"
            "(3, 2, 'Wettersteingebirge', 4, 3, 1, 3, 'T')"
        )

        # Summits
        con.execute(
            'INSERT INTO "GIPFEL" ("ID", "GIP_GUID", "GEBIET_ID", "GIPFEL", "QG", "B", "X", "POSNR", "TYP", "H", "PRIVAT", "GPS_B", "GPS_L") VALUES '
            "(1, ?, 1, 'Falkenstein', 3, 'T', 'F', 1, 1, 381, 'F', 50.9167, 14.2178),"
            "(2, ?, 1, 'Teufelsturm', 3, 'T', 'F', 2, 1, 360, 'F', 50.9125, 14.2286),"
            "(3, ?, 2, 'Lokomotive', 2, 'T', 'F', 1, 1, 312, 'F', 50.9631, 14.0736),"
            "(4, ?, 3, 'Schüsselkarspitze', 3, 'T', 'F', 1, 2, 2551, 'F', 47.3961, 11.1194)",
            tuple(str(uuid.uuid4()) for _ in range(4)),
        )

        # Routes (Saxon classics + 1 Alpine multi-pitch with MSL)
        con.execute(
            'INSERT INTO "WEGE" ("ID", "WEG_GUID", "GIPFEL_ID", "WEG", "QW", "SI", "B", "GRDX", "GRDXOU", "GRDXRP", "GRDO", "BESCHREIBUNG", "TYP", "POSNR", "EB_TEXT", "PRIVAT") VALUES '
            "(1, ?, 1, 'Schusterweg', 3, 2, 'T', 3, 3, 3, NULL, 'Historischer Normalweg durch den markanten Kamin zum Gipfel.', 0, 1, 'Oscar Schuster u. a., 1892', 'F'),"
            "(2, ?, 1, 'Turnerweg', 2, 2, 'F', 3, 3, 3, NULL, 'Klassische Südostroute mit luftigem Übertritt.', 0, 2, 'A. Kunze u. a., 1864', 'F'),"
            "(3, ?, 1, 'Kotzwand', 3, 0, 'T', 7, 8, 8, NULL, 'Anspruchsvolle Wandkletterei an der Südwand.', 0, 3, 'O. Perry-Smith, 1906', 'F'),"
            "(4, ?, 2, 'Alter Weg', 3, 0, 'T', 8, 8, 9, NULL, 'Berühmter Klassiker durch den Überhang.', 0, 1, 'O. Perry-Smith u. a., 1906', 'F'),"
            "(5, ?, 3, 'Alter Weg', 2, 1, 'F', 4, 4, 4, NULL, 'Schöne Kletterei über die markante Kante.', 0, 1, 'E. Fehrmann u. a., 1903', 'F'),"
            "(6, ?, 4, 'Südostwand', 3, 1, 'T', 0, 0, 0, 'VII-', 'Klassische alpine Mehrseillängenroute im festen Wettersteinkalk.', 10, 1, 'F. Peters u. a., 1934', 'F')",
            tuple(str(uuid.uuid4()) for _ in range(6)),
        )

        # Alpine multi-pitch MSL metadata on route 6
        con.execute(
            'INSERT INTO "MSL" ("ID", "WEG_ID", "NSL", "L", "TZ", "TK", "TA", "GRDXUIAA", "GRDXAUIAA", "GRDAUIAA", "ZUSTIEG", "ABSTIEG", "SICHERUNG") '
            "VALUES (1, 6, 10, 350, '1.5', '4.5', '2.0', 15, 13, 0, 'Vom Wangalm-Zustieg über Geröllfeld zum Wandfuß.', 'Abseilen oder Abstieg über den Normalweg.', 'Normalhaken und mobile Sicherungsmittel.')"
        )

        # Synthetic ascents across 2025-2026 (lead, follow, attempt)
        ascents = [
            (1, 1, "2025-05-18", "Trockener Fels am Morgen.", 1, [(1, 1, 3, "F", "T", 3), (2, 10, 3, "F", "F", 3)]),
            (2, 2, "2025-05-18", "Als zweite Tour des Tages.", 2, [(2, 1, 3, "F", "T", 3), (1, 10, 3, "F", "F", 3)]),
            (3, 5, "2025-07-06", "Herrliche Aussicht im Elbtal.", 1, [(1, 1, 13, "F", "T", 4), (2, 10, 3, "F", "F", 4)]),
            (4, 3, "2025-09-14", "Schlüsselstelle knapp verpasst.", 1, [(1, 1, 1, "T", "T", 7), (2, 10, 1, "F", "F", 7)]),
            (5, 1, "2026-04-12", "Saisonauftakt am Falkenstein.", 1, [(1, 1, 3, "F", "T", 3), (2, 10, 3, "F", "F", 3)]),
            (6, 3, "2026-05-03", "Sauber durchgeklettert.", 1, [(1, 1, 3, "F", "T", 8), (2, 10, 3, "F", "F", 8)]),
            (7, 4, "2026-06-14", "Unvergessliche Tour am Teufelsturm.", 1, [(1, 1, 3, "F", "T", 9), (2, 10, 3, "F", "F", 9)]),
            (8, 2, "2026-06-14", "Gemütlicher Ausklang im Abendlicht.", 2, [(2, 1, 3, "F", "T", 3), (1, 10, 3, "F", "F", 3)]),
            (9, 6, "2026-08-09", "Fester Kalk und bestes Bergwetter.", 1, [(1, 5, 3, "F", "T", None), (2, 5, 3, "F", "T", None)]),
        ]

        seil_id = 1
        for beg_id, weg_id, datum, notiz, posnr, team in ascents:
            con.execute(
                'INSERT INTO "BEGEHUNGEN" ("ID", "BEG_GUID", "WEG_ID", "DATUM", "NOTIZ", "POSNR", "X", "DU") '
                "VALUES (?, ?, ?, ?, ?, ?, 'F', 'F')",
                (beg_id, str(uuid.uuid4()), weg_id, datum, notiz, posnr),
            )
            for idx, (person_id, art, stil, versuch, v_flag, grdx) in enumerate(team, start=1):
                con.execute(
                    'INSERT INTO "SEILSCHAFT" ("ID", "BEGEHUNG_ID", "PERSON_ID", "ART", "STIL", "VERSUCH", "V", "POSNR", "GRDXBEG") '
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (seil_id, beg_id, person_id, art, stil, versuch, v_flag, idx, grdx),
                )
                seil_id += 1

        # Synthetic day note on featured day 2026-06-14
        con.execute(
            'INSERT INTO "TAGESNOTIZ" ("ID", "DATUM", "NUTZER", "TITEL", "NOTIZ", "DRUCKEN", "PRIVAT") '
            "VALUES (1, '2026-06-14', 1, 'Schrammsteine im Juni', 'Früher Start, trockener Sandstein und klare Sicht bis zur Bastei.', 'F', 'F')"
        )

        con.commit()
    finally:
        con.close()

    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build or serve a minimal synthetic SQLite database for documentation screenshots."
    )
    parser.add_argument("--db", type=Path, help="Output path for the synthetic SQLite database.")
    parser.add_argument("--serve", action="store_true", help="Serve app.py against the synthetic database.")
    parser.add_argument("--port", type=int, default=8765, help="Port for --serve (default: 8765).")
    args = parser.parse_args(argv)

    if args.db:
        db_path = build_synthetic_db(args.db.resolve())
        print(f"Built synthetic documentation DB: {db_path}")
        if not args.serve:
            return 0
    elif args.serve:
        tmp_dir = Path(tempfile.mkdtemp(prefix="tblight-doc-shots-"))
        db_path = build_synthetic_db(tmp_dir / "TB6.sqlite")
        print(f"Serving synthetic documentation DB: {db_path} on http://127.0.0.1:{args.port}")
    else:
        parser.print_help()
        return 0

    env = os.environ.copy()
    env["TB_DB_PATH"] = str(db_path)
    return subprocess.call(
        [sys.executable, str(ROOT / "app.py"), "--host", "127.0.0.1", "--port", str(args.port)],
        env=env,
    )


if __name__ == "__main__":
    raise SystemExit(main())

# Getting Started

After launching Tourenbuch light (`tblight.cmd` on Windows, `Tourenbuch light.command` on macOS, or `tblight` in Terminal on macOS/Linux) for the first time, you start with a clean, empty climbing logbook. Two quick steps unlock the full experience.

## 1. Set Up Your Logbook Owner

Personal features — such as the **Only my ascents** filter, lead and follow breakdowns, personal summit discovery numbers, rope-partner rankings, and climbing-day notes — depend on knowing which person in the database is you.

1. When no owner is configured yet, a dismissible notice at the top of the screen links directly to the **Persons** tab (you can also click **Persons** in the top navigation bar at any time).
2. Click **+ Person**.
3. Enter your first name, last name, and optional nickname.
4. On an empty database, the **Set as logbook owner** checkbox is already checked for you. Click **Save**.

If you already created persons earlier without setting an owner, select your entry in the **Persons** list and click **Set as logbook owner** in the detail pane.

Once set, your entry shows the **Me** badge, personal filters and statistics activate immediately without reloading the page, and the **Database** tab displays your name as the active logbook owner.

## 2. Populate Climbing Areas (Optional Starter Catalog)

You can either create countries, regions, areas, summits, and routes manually on the **Areas & routes** tab, or start immediately with a pre-built climbing catalog:

1. Download a standalone `.tblight.zip` starter catalog package from [GitHub Releases](https://github.com/xtough/tblight/releases) (for example, the curated *Sächsische Schweiz* starter package containing 13 areas, 1,132 summits with GPS coordinates, and 14,093 routes).
2. Open the **Database** tab in Tourenbuch light.
3. Under **Catalog Import**, choose the downloaded `.tblight.zip` file and leave the default conflict mode (**Fill missing**).
4. Click **Preview import** to inspect what will be added.
5. Click **Import catalog** to merge the catalog safely into your database.

Catalog import is additive: it never overwrites your personal ascents, rope teams, persons, or local notes, and it automatically saves a `.previous` rollback copy first. See [Backup, Restore and Catalogs](./backup-and-catalogs.md) for all conflict modes.

> **Summit Geolocation Attribution**: Coordinates in the curated Elbsandstein (*Sächsische Schweiz*) starter catalog package are sourced from [db-sandsteinklettern.gipfelbuch.de](http://db-sandsteinklettern.gipfelbuch.de/) with attribution to **Jörg Brutscher** and `sandsteinklettern.de`.

## 3. Log Your First Climb

1. Add your climbing partners on the **Persons** tab with **+ Person** (leave **Set as logbook owner** unchecked).
2. Open **Areas & routes**, navigate to a route, and click **+ Ascent** in the route detail pane (or open a date under **Ascents** and click **+ Ascent**).
3. Choose the date, add rope-team members with their role (lead, follow, alternating lead, etc.) and style, and click **Save**.

## Switching the Interface Language

Tourenbuch light starts in your browser language if it is English or German (defaulting to German otherwise). Use the **DE | EN** switch in the top-right corner of the header at any time; your preference is remembered in your browser.

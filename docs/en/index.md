---
layout: home

hero:
  name: Tourenbuch light
  text: Lightweight Local Climbing Logbook
  tagline: Fast, offline-ready climbing logbook stored in a single SQLite file — start fresh in seconds or bring your legacy Tourenbuch VI history along.
  actions:
    - theme: brand
      text: Installation
      link: /installation
    - theme: alt
      text: Getting Started
      link: /getting-started
    - theme: alt
      text: User Guide
      link: /user-guide
    - theme: alt
      text: Auf Deutsch lesen
      link: /de/

features:
  - title: Zero-Setup Desktop Packages
    details: Self-contained releases for Windows 11, macOS, and Linux — no Python, Node.js, or database server installation required.
  - title: Completely Local & Offline
    details: Your climbing logbook lives in one SQLite file on your machine with built-in online backups and validated restores.
  - title: Ready-to-Import Area Catalogs
    details: Populate climbing areas such as Sächsische Schweiz in seconds using standalone catalog packages without overwriting personal ascents.
  - title: Rich Climbing Analytics
    details: Explore geographic hierarchies, yearly activity heatmaps, lead and follow breakdowns, personal summit progress, and alpine multi-pitch metadata.
---

<div class="docs-banner">
  <img src="../assets/tourenbuch-light-social-preview-v2.jpg" alt="Tourenbuch light — Elbsandstein climbing logbook banner" />
</div>

## What Is Tourenbuch light?

**Tourenbuch light** is a minimalist, browser-based climbing logbook that runs locally on your computer and stores all data in a single SQLite database (`TB6.sqlite`).

You can start a brand-new logbook from scratch without any legacy software, import curated area catalogs (such as *Sächsische Schweiz*), and back up your entire logbook with one click. If you previously used the classic 2012 *Tourenbuch VI* desktop software, an optional migration workflow lets you bring decades of historical climbs into SQLite as well.

- [Install on Windows 11, macOS, or Linux and learn how upgrades work](./installation.md)
- [Set up your logbook owner and import starter areas](./getting-started.md)
- [Browse every view in the User Guide](./user-guide.md)
- [Back up, restore, and import catalog packages](./backup-and-catalogs.md)
- [Optional: Migrate from a Tourenbuch VI backup](./migration.md)

## Acknowledgements

- **Iven Eissner**: Heartfelt thanks to Iven Eissner ([gipfelbuch.de/tourenbuch](http://www.gipfelbuch.de/tourenbuch/)) for creating and maintaining the original *Tourenbuch* applications, which served as a trusted companion for more than 25 years and inspired this independent open-source successor.
- **Jörg Brutscher & sandsteinklettern.de**: Summit geolocations in the curated Elbsandstein starter catalog package are sourced from [db-sandsteinklettern.gipfelbuch.de](http://db-sandsteinklettern.gipfelbuch.de/) with kind permission and attribution to Jörg Brutscher.

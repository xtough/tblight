# Design

## Context

See `proposal.md` for motivation and issue #17 context.

### Tourenbuch VI grading model (verified against `TB6.sqlite`)

Each row in `WEGE` stores up to three difficulty indices in the **Saxon climbing scale**, all referencing `GRADE(GRDX, GRD, GRDR)`:

| Column | Style (`BEGSTIL`) | Meaning | `TB6.sqlite` non-zero rows |
|---|---|---|---|
| `GRDX` | `af` (`BEWERTUNG=1`) | **Base grade (`a.f.`, *alles frei*)**: Saxon style permitting resting in rings and teammate support (*mit Unterstützung*). | 16,133 / 16,261 |
| `GRDXOU` | `af (o.U.)` (`BEWERTUNG=2`) | **Unsupported (`o.U.`, *ohne Unterstützung*)**: resting in rings permitted, no teammate support. | 815 (plus 3,958 with `0`, 11,488 `NULL`) |
| `GRDXRP` | `RP` / `flash` / `o.s.` (`BEWERTUNG=3`) | **Redpoint (`RP`, *Rotpunkt*)**: full pitch in one go without resting. *Onsight* (`o.s.`) and *flash* share this same grade. | 2,814 (plus 3,132 with `0`, 10,315 `NULL`) |

Example in Saxon guidebook notation (`WEGE.GRAD`): `IXa (IXb) RP IXc` → `GRDX = IXa` (*a.f.*), `GRDXOU = IXb` (*o.U.*), `GRDXRP = IXc` (*RP*).

Additionally, routes outside (or converted to) the Saxon scale carry an **original grade** text column:

- `WEGE.GRDO` (`TEXT`, non-empty on 1,554 rows): the grade as published in the area's local scale (e.g. `'5+'`, `'6b+'`, `'5.10a'`, `'VIIa (IXa)'`).
- `GEBIETE.SKALA` (`INTEGER`, nullable, no FK in Firebird/TB6) → `SKALEN(ID, SKALA, AKZ)` (e.g. `(3, 'französisch', 'franz.')`, `(4, 'UIAA', 'UIAA')`, `(5, 'US (Yosemite Decimal System)', 'US (YDS)')`, `(13, 'norwegisch', NULL)`).

Real-data edge cases observed in `TB6.sqlite`:
1. **`0` as an unset sentinel**: `GRADE` contains row `(0, NULL, NULL)`. Thousands of `WEGE` rows store `GRDXOU = 0` or `GRDXRP = 0` instead of `NULL`.
2. **Missing or unnamed scales**: 107 routes with non-empty `GRDO` belong to areas where `GEBIETE.SKALA IS NULL`, and 39 belong to `SKALEN.ID = 11` where both `SKALEN.SKALA` and `SKALEN.AKZ` are `NULL`.
3. **Missing `AKZ`**: `SKALEN.ID = 13` (`'norwegisch'`) has `AKZ = NULL`.

### Constraints

- `TB6.sqlite` remains the sole contract between migration and application; no schema or migration changes.
- Per the project's localization decision (`.github/development-journal.md`), only UI chrome/labels are translated; database contents — including `SKALEN.SKALA` / `SKALEN.AKZ` and `WEGE.GRDO` — are displayed as stored.

## Goals / Non-Goals

**Goals:**
- Return `GRAD_OU_TEXT`, `GRAD_RP_TEXT`, `SKALA`, and `SKALA_AKZ` (alongside existing `w.*` including `GRDO`) from `_fetch_weg_detail()` in `app.py`.
- Display the three Saxon grades and optional original grade accurately in `WegDetailPanel` with semantically correct DE and EN labels.
- Keep backend and frontend tests isolated from `TB6.sqlite` while mirroring the real `SKALEN` / `GEBIETE.SKALA` / `WEGE.GRDO` schema in `test_app_api.py`.

**Non-Goals:**
- Adding `GRDO` to `WegPayload` (`POST /api/wege`, `PUT /api/wege/{id}`) — `write-api` payload expansion is out of scope for this bug fix.
- Displaying `WEGE.GRDSP` (jump grades, e.g. `2 / V`) or `WEGE.GRAD` preformatted string — separate concern.
- Changing how `WegeView` or `GipfelDetailPanel` tables render the grade column (they continue showing the base grade).
- Translating `SKALEN.SKALA` database values into English.

## Decisions

### 1. Resolve grade texts and area scale via `LEFT JOIN` in `_fetch_weg_detail()`

Extend `_fetch_weg_detail()` in `app.py`:

```sql
SELECT w.*, g.GRDR as GRAD_TEXT,
       gou.GRDR as GRAD_OU_TEXT,
       grp.GRDR as GRAD_RP_TEXT,
       gp.GIPFEL, gp.GPS_B, gp.GPS_L,
       ge.GEBIET, ge.ID as GEBIET_ID,
       sk.SKALA as SKALA, sk.AKZ as SKALA_AKZ,
       r.REGION
FROM WEGE w
JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
LEFT JOIN SKALEN sk ON sk.ID = ge.SKALA
LEFT JOIN REGIONEN r ON r.ID = ge.REGION_ID
LEFT JOIN GRADE g ON g.GRDX = w.GRDX
LEFT JOIN GRADE gou ON gou.GRDX = w.GRDXOU
LEFT JOIN GRADE grp ON grp.GRDX = w.GRDXRP
WHERE w.ID = ?
```

- **Rationale**: Mirrors `GET /api/wege` for `gou`/`grp` and `app.py`'s lookup-column naming (`r.REGION`, `gs.GESTEIN`, `ge.GEBIET`). `WEGE` has no `SKALA` column, so `SKALA` does not collide with `w.*`. Because `GRADE(0)` has `GRDR = NULL`, `LEFT JOIN GRADE` naturally returns `None` for both `NULL` and `0` indices without extra `CASE` logic.
- **Alternative considered**: Reading `WEGE.GRAD` (TB6's cached composite string) instead of joining `GRADE`. Rejected — consistent with the project's decision not to rely on TB6's trigger/UI-maintained denormalized caches, because `POST /api/wege` and `PUT /api/wege/{id}` write `GRDX`/`GRDXOU`/`GRDXRP` without computing `WEGE.GRAD`.

### 2. Separate rows and descriptive labels in `WegDetailPanel`

Keep separate key-value rows inside the `Bewertung` / `Rating` section of `WegDetailPanel.tsx`, omitting optional rows when absent:

| Field | i18n key | German | English | Shown when |
|---|---|---|---|---|
| `GRAD_TEXT` | `col.grad` | `Grad` | `Grade` | Always (`–` if unset) |
| `GRAD_OU_TEXT` | `weg.withoutSupport` | `Ohne Unterstützung (o.U.)` | `Without support (o.U.)` | `weg.GRAD_OU_TEXT` is non-empty |
| `GRAD_RP_TEXT` | `weg.redpoint` | `Rotpunkt` | `Redpoint` | `weg.GRAD_RP_TEXT` is non-empty |
| `GRDO` + `SKALA` | `weg.originalGrade` | `Originalgrad` | `Original grade` | `weg.GRDO?.trim()` is non-empty |

- **Rationale**: Renaming `'weg.onsight'` → `'weg.withoutSupport'` eliminates the misleading key name from both catalogs (and `tsc` guarantees `de.ts` and `en.ts` stay in lockstep). Keeping the base label as plain `Grad` / `Grade` avoids clutter for routes without `o.U.`/`RP` variants (~78% of routes) while clearly distinguishing `o.U.` and `RP` when present.
- **Alternative considered**: Rendering a single combined Saxon guidebook line like `VI (VIIIa) RP IXa`. Rejected by user preference — separate rows are easier to scan in a key-value detail panel, especially when paired with `Originalgrad`.

### 3. Formatting `GRDO` with area scale

When `weg.GRDO?.trim()` is non-empty:
- Resolve `scale = weg.SKALA?.trim() || weg.SKALA_AKZ?.trim() || null`.
- Render `<Grade grdx={null} text={grdo} />` followed by ` ({scale})` when `scale` is non-null, or just `<Grade grdx={null} text={grdo} />` when `scale` is null (covering areas with `GEBIETE.SKALA IS NULL` or `SKALEN.ID = 11`).
- **Rationale**: Reusing `<Grade>` gives visual consistency with the Saxon grade badges. Preferring `SKALA` over `SKALA_AKZ` avoids cryptic abbreviations (`franz.`) and works uniformly for scales without `AKZ` (`norwegisch`). Keeping `GRDO`, `SKALA`, and `SKALA_AKZ` optional on `WegDetail` in `frontend/src/api/types.ts` preserves compatibility with minimal test fixtures.

## Risks / Trade-offs

- **Unconstrained/custom test DBs missing `SKALEN` table** → `test_app_api.py`'s `CONSTRAINED_SCHEMA` will add `SKALEN`, `GEBIETE.SKALA`, and `WEGE.GRDO` matching real `TB6.sqlite`. Real migrated `TB6.sqlite` databases always contain `SKALEN` (migrated verbatim from Firebird). `legacy_client` tests only query `/api/gipfel`, so adding `LEFT JOIN SKALEN` to `_fetch_weg_detail()` does not break them.
- **Duplicate-looking grade when `GRDO` equals `GRAD_TEXT`** → Occurs on 35 of 16,261 rows in `TB6.sqlite` (e.g. a Bohemian or unscaled area where `GRDO` happens to match the Roman numeral). Showing `GRDO` unconditionally when non-empty is simpler and faithful to the stored data (e.g. `VIIIa (böhmisch)` still conveys that the Bohemian grade matches the Saxon grade).

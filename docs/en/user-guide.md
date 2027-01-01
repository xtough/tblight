# User Guide

Tourenbuch light is organized into five top-level tabs. Navigation state, filters, and open detail panels are reflected in the browser URL, so browser Back and Forward work naturally and views can be bookmarked.

## Editing in the detail pane

Editors use compact fields that adapt to the available width. On desktop, scroll the page to reach the rest of the editor; on smaller screens, scroll the open panel while the background stays fixed. **Save** and **Cancel** remain at the end of the form.

Secondary fields are grouped in expandable sections. Use their headings with the mouse or keyboard (**Enter** or **Space**) to open or close them. Several sections can stay open at once. Collapsing a section does not save, discard, or clear your entries; **Save** includes changes in closed sections too. If validation finds an invalid field in a closed section, it opens the section and focuses that field. Unsaved edits still require confirmation before you leave.

## Areas and Routes

The **Areas & routes** tab is the geographic explorer for your climbing catalog, organized as `Country -> Region -> Area -> [Summit group] -> Summit -> Route`.

![Areas and routes explorer with Falkenstein and Schusterweg selected](../assets/en/wege.png)

- **Tree and List modes**: Switch between the lazy collapsible hierarchy tree and a paginated flat route list.
- **Filtering**: Narrow down by country, region, area, Saxon grade range, text search, or **Only my ascents** (including attempts).
- **Breadcrumb navigation**: Click any ancestor segment in the breadcrumb trail to jump back up the hierarchy.
- **Route details**: Displays Saxon grades (`a.f.`, `o.U.`, `RP`), jump grades, original grades with local area scale, quality stars, protection rating, guidebook notes, parent/child route variants, personal summit progress, and all recorded ascents.
- **Alpine and multi-pitch routes**: Routes with multi-pitch metadata or route type *Alpine climbing route* display a dedicated **Alpine / Multi-pitch** section showing pitch count, climbing length, decimal-hour approach/climbing/descent times, UIAA grades (including aid `A0`–`A5`), and approach/descent/protection notes, plus compact inline badges in route and ascent lists.
- **In-place editing and ordering**: Create, edit, and safely delete items at every hierarchy level directly in the detail pane. Drag the reorder handle (`⠿`) — via mouse, touch, or keyboard — to reorder siblings within the same parent scope.

### Editing routes and summits

The route editor keeps location, grades, quality, protection, and your note visible. Open **Attributes** for the seven groups of route properties, **Description** for description/crux/tip, or **Further metadata and guidebooks** for flags, closure, and guidebook entries. **Alpine / Multi-pitch** retains its separate controls; collapsing it does not remove metadata.

![Compact route editor with primary fields and expandable secondary sections](../assets/en/route-editor.png)

The summit editor keeps area/group, ratings, height, coordinates, and your note available. Open **Further summit metadata** for alternate name and flags, or **Closure** for status and seasonal day/month bounds. Inline group creation and map coordinate selection remain available.

![Compact summit editor with location fields and collapsed metadata and closure sections](../assets/en/summit-editor.png)

## Ascents

The **Ascents** tab lets you browse your climbing history chronologically as a `Year -> Month -> Day` tree or a newest-first flat list.

![Ascents temporal view showing climbing day details and a day note](../assets/en/begehungen.png)

- **Year view with calendar heatmap**: Selecting a year displays summary statistics (total ascents, lead, follow, attempts, climbing days, distinct routes, summits, and areas) and a yearly activity heatmap where clicking any active day opens that day directly.
- **Climbing-day details and day notes**: Selecting a day lists all climbs in day order alongside editable **Day notes** belonging to the active logbook owner.
- **Logging and quick-logging helpers**: Create, edit, or delete ascents from either route detail or day detail. The editor provides **Today**, **Last used date**, and **Repeat last rope team** helpers during your current browser session, and derives automatic grades from route and style unless you set an explicit override.
- **Owner scoping**: Defaults to your own ascents (marking attempts clearly). Uncheck **Only my ascents** to include historical or third-party ascents stored in the database.

### Editing ascents

Route selection, date helpers, and each rope-team member's person, role, style, and attempt remain visible. Open **Note and historical numbering** for the ascent note and historical route ascent number, or a member's **Note and manual grade** for their note and stored/manual grade override. Closed sections keep their entries when you reorder members. The same form works from route and climbing-day details.

![Compact ascent editor with two rope-team members and expandable optional details](../assets/en/ascent-editor.png)

## Persons

The **Persons** tab manages everyone who appears in your logbook — yourself and your rope partners.

![Persons view showing logbook owner and shared climbing statistics with a rope partner](../assets/en/personen.png)

- **Search, filter, and sort**: Search by name or nickname, toggle **Only my rope partners**, and sort alphabetically, by shared ascent count, or by last climbed date.
- **Shared statistics**: Selecting a partner displays their metadata, shared climbing summary (successful ascents, lead/follow split, attempts, active date span, highest grade, favorite areas), and clickable shared ascents.
- **Safe deletion**: Logbook users cannot be deleted. Removing a partner who appears in rope teams requires explicit confirmation and removes only that partner's rope-team entries while keeping the ascents intact for everyone else.

Person, upper-hierarchy, creation, and day-note forms follow the same responsive scrolling conventions. Short forms keep their fields together rather than adding unnecessary sections.

## Statistics

The **Statistics** tab provides a live overview of your successful climbs — computed directly from rope-team entries without stale caches.

![Statistics view showing summary cards, ascents per year, and grade distribution](../assets/tblight-statistics.png)

- **Summary figures**: Successful ascents, lead, follow, attempts, distinct routes, summits, areas, earliest ascent, and latest ascent.
- **Charts**: Stacked lead/follow **Ascents per year** and **Grade distribution**, plus **Top rope partners** and **Most visited areas**.

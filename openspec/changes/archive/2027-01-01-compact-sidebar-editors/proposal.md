# Proposal

## Why

Sidebar editors consume excessive vertical space and desktop detail panes compete with page scrolling, making long forms difficult to use with a keyboard or on short viewports. Issue #99 calls for a consistent compact layout without sacrificing fields, readable labels, or accessible editing.

## What Changes

- Introduce responsive compact field layouts and selective disclosures, not tabs: primary fields remain visible while secondary metadata is grouped logically.
- Let the page own vertical scrolling during desktop editing and the modal own it during narrow-screen editing, with no competing inner form scroll region.
- Preserve entered values, validation, dirty-navigation guards, participant ordering, and existing mutation behavior when sections collapse or the layout changes.
- Reveal invalid fields in collapsed sections before moving focus; keep editor actions and focused controls reachable and unobscured.
- Apply comparable layout conventions to geographic creation/editing and person editors, without forcing disclosures onto short forms.
- Verify desktop, short-height, narrow-screen, keyboard-only, and zoom workflows. Update both user manuals and only screenshots affected by the new layouts, using synthetic data.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: Compact sidebar editing, selective disclosures, single-owner scrolling during editing, and accessible validation/focus behavior.
- `documentation`: Document the editor interaction model in English and German with current, language-matched synthetic screenshots where needed.

## Impact

- Shared `frontend/src/components/DetailPanel.*`, `EditControls.*`, and a small reusable disclosure/field-group layer; affected editor views and their tests, including ascent, route, summit, upper hierarchy, creation, and person forms.
- Existing React Aria Components and CSS Modules provide the required building blocks; no new runtime dependency or generic form framework is planned.
- `docs/en/user-guide.md`, `docs/de/benutzerhandbuch.md`, and relevant `docs/assets/en/` and `docs/assets/de/` images; reuse `scripts/capture_doc_screenshots.py` for synthetic data.
- No backend/API, database/schema, migration, or workflow-configuration changes. Read-only browsing behavior is not being redesigned.

# Arus 1.5 — native FoehnCraft capability registry

## Added
- Workbench → **Katalog FoehnCraft** (also in solver settings): read the selected real engine's structured `commands --json` inventory, shown with actual version, ID, category, native descriptions and conservative audited Arus workflow status. Filter by ID/description, native category, or status. Read-only: never executes an enumerated command.
- 2.3.0 baseline status: 61 tool IDs in 23 categories: 6 have equivalent workflow coverage, 14 related partial workflows, 41 unverified. Never count this as 6 physical features or an overall support percentage; the native catalogue describes tool contracts rather than a flat CFD feature list.
- Token-protected API, no project writes, validation for format/types/duplicate IDs/row and text limits; cache by selected executable path, mtime and size; other solver versions explicitly unverified. Missing solver explains next step. ID/EN filters/labels; official native descriptions remain verbatim English. Top close and bounded scroll visible at smaller desktop size.
- Offline compact updater now accepts installations 1.2–1.4. Windows execution still unverified.

## Test/critique
- Three focused native tests including real executable catalogue, malformed and version-mismatch data, missing solver.
- Initial GUI test expected searching 'reactor' to return only one match, but two native summaries contain the word. Corrected test to use exact tool ID query rather than artificially narrowing legitimate search results.
- Screenshot inspection exposed that the modal's original Close button could be below a long list. Added a visible top Close and independently scrollable bounded list. Installed Linux Chromium retest passed native list count, category/status/search filters, ID/EN, token rejection, missing solver and no project revision changes.
- Remaining: use this registry to map actual native tool contracts and add verified workflows by domain, not only add labels. Native model scope, CAD constraint solver, complex mesh and post limitations from masterplan remain.

- Retest after layout improvement and final version label: actual GUI capability scenario passed; all 20 simulated persona regression workflows passed. Native catalogue response measured 21,167 bytes and 0.009 s cold read on this cloud run (not a Windows performance claim).

- Full installed Linux regression: **75/75 tests passed**, including newly added capability and compact updater tests. Full 20 persona baseline 20/20.

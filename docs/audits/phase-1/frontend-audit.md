# Frontend usability audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** Trust Universe, Authority DNA, Investigations, Evidence Room, Snapshot Comparison; the other screens only open.
**Method:** `frontend/e2e/walkthrough.mjs` drives Microsoft Edge through whole investigations on the running system. The pictures were
then looked at. 73 automatic tests check the parts.

## Results

| Step | Result | Picture |
|---|---|---|
| Log in; a wrong password is explained; scripts cannot read the token | pass | |
| Graph, search, inspect an item | pass | [map](screenshots/01-trust-universe.png), [item](screenshots/02-inspect-a-node.png) |
| Filter relationships | pass | [filter](screenshots/03-filter-relationships.png) |
| Hypothetical connections only on request | pass | |
| An earlier date, and what is new since | pass | [history](screenshots/04-history.png) |
| Filter problems, open one, open its evidence, close with Escape | pass | [problem](screenshots/05-investigation-circular-trust.png), [record](screenshots/06-evidence-record.png) |
| Route of a permission, its origin, inflation, attenuation, running copies | pass | [authority](screenshots/07-authority-dna.png), [route](screenshots/08-authority-lineage.png), [copies](screenshots/09-running-copies.png) |
| Record a finding; download it as PDF and JSON | pass | [finding](screenshots/10-recorded-finding.png) |
| Check the ledger and the source records | pass | [integrity](screenshots/11-integrity.png) |
| Compare two states | pass | [comparison](screenshots/12-snapshot-comparison.png) |
| Unknown names are explained; no script errors | pass | |
| A window as narrow as a phone does not scroll sideways | pass | [phone](screenshots/13-phone.png) |
| Accessibility rules WCAG 2 A and AA, checked by axe-core on five screens | no violation | |

## What the automatic checks missed
All steps had passed, and the pictures still showed two flaws: names crossed out by their own connection (P1-031), and a map without a
margin (P1-032). Both are fixed. The lesson: look at the screen.

## Limitations
- No other person has tried it. Whether people understand it, and decide better with it, is unknown.
- Automatic accessibility checks find only a part of all problems. No screen reader was tried.
- On the map of the whole company, names are too small to read without zooming. Search and filters are the way in.
- Only Microsoft Edge was used.

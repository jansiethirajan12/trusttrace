# User experience audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md). Judged by reading the screens as each role. No real person in these roles was asked.

| Role | Can they do their work today? |
|---|---|
| Technology risk officer | No. There are findings, but no risks |
| Access governance specialist | Partly: excellent explanation, nothing to approve or review |
| Application owner | Partly: what depends on my system, yes; what I must do, no |
| Control owner | No |
| Project manager | Partly: security gates only |
| Information security specialist | Yes |
| Senior risk manager | No overview of risks or decisions |
| Bank recruiter | Sees good engineering, must guess the fit |

Accessibility was tested before on all screens with axe-core (WCAG 2 A and AA) without violations. Colour is used only for how something is known, and that is kept.

<!-- gaps G-UX -->
### G-UX-01: The screens speak to security researchers

**High**, user experience, planned for Phase 13, status: **open**

- **Today:** The menu follows an attack: discover, investigate, rehearse, prove. A control owner or project manager has no entry point, and terms like 'Authority DNA' are not explained in bank language.
- **Expected:** Areas a bank knows, with the special tools inside them, and short explanations where a term is used.
- **Why it matters:** Visitors decide in the first minute.
- **Consequence:** A recruiter for technology risk may think it is the wrong project.
- **Fix:** New information architecture.
- **How:** Add each area when it works, never an empty menu item; reorder in Phase 13.
- **Depends on:** G-ARC-01
- **Accepted when:** Each of the eight roles in the brief reaches their task from the menu.
- **Test:** Tasks per role in the browser test.

### G-UX-02: No screens for users and the audit log

**Low**, user experience, planned for Phase 13, status: **open**

- **Today:** `/users`, `/audit` and `/status` work in the API; no screen uses them.
- **Expected:** An administrator can do this in the website.
- **Why it matters:** An audit log nobody can read helps nobody.
- **Consequence:** Administration needs the technical page `/docs`.
- **Fix:** An administration screen.
- **How:** Two tables and one form on the existing requests.
- **Depends on:** none
- **Accepted when:** An administrator can add a login and read who did what.
- **Test:** Website test and browser test.
<!-- end -->

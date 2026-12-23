# EELP visual QA checklist

Run this checklist after every build in Power Apps Studio, before publishing, at three window widths: 390 px (phone), 800 px (tablet) and 1366 px (desktop), in day mode and in night mode. Record the result per item (pass, fail with screenshot, not applicable). The checklist closes the live part of the Fluent design and responsive behaviour scores in `docs/qa-report.md`. Release 1.3 specification: `app/app-spec-sharepoint.md`; build order: `docs/studio-build-checklist.md`.

## 1. Application shell and responsiveness

| # | Check | Expected |
|---|---|---|
| 1.1 | Header | Every screen: screen icon, EELP, screen title, Night mode or Day mode button, user name and home role (user hidden on phone) |
| 1.2 | Command bar | Every screen: Home breadcrumb button, trail such as `/ Leave / New leave request`, the screen commands, Refresh; scrolls horizontally on phone |
| 1.3 | Navigation at 390 px | Bottom bar with five items (Home, My work, Approvals, Leave, Expenses); no side navigation |
| 1.4 | Navigation at 800 px | Icon rail 64 px wide; no labels; no bottom bar |
| 1.5 | Navigation at 1366 px | Navigation 248 px wide with section captions (Workspace, Requests, Operations, Insights and administration) and labels; the current module is highlighted with the Selected token and semibold accent text |
| 1.6 | Detail panel | On list screens at 800 and 1366 px, selecting a row opens the 360 px panel on the right; Close panel hides it; at 390 px selecting a row opens Record detail |
| 1.7 | Tiles | Home, Approvals and Visitors tiles in 1, 2 and 4 columns at the three widths; no tile overlaps another |
| 1.8 | Grids | Column header visible from 640 px; on phone the row fields stack and stay readable |
| 1.9 | Forms | Fields one per row on phone, two per row on tablet and desktop |
| 1.10 | Scrolling | Content scrolls vertically; header, command bar and bottom bar stay in place |
| 1.11 | Text growth | With the device font enlarged, labels wrap rather than clip |
| 1.12 | Orientation | Rotating a phone or tablet keeps the layout usable |

## 2. Fluent tokens, themes and typography

| # | Check | Expected |
|---|---|---|
| 2.1 | Font | Segoe UI everywhere; no default font remains |
| 2.2 | Type scale | Display 24 Semibold (greeting, record title), screen title 20 Semibold, headings 16 Semibold, body 14, captions and pills 12, metrics 28 |
| 2.3 | Colours | Only the tokens in section 4.3 of the specification (`app/theme/fluent-tokens.json`); one accent colour |
| 2.4 | Night mode | Night mode switches every screen: backgrounds, cards, navigation, inputs, pills and icons; Day mode switches back |
| 2.5 | Spacing | Gaps and padding are 4, 8, 12, 16, 24 or 32 px |
| 2.6 | Shape and elevation | Cards and tiles radius 8 with the regular shadow; buttons and inputs radius 4; chips and pills radius 12; header light shadow; detail panel regular shadow |
| 2.7 | Buttons | Primary filled accent; secondary outlined; subtle and command buttons without fill; danger red only for Report lost; hover and pressed states visible in both themes |
| 2.8 | Status pills | Approved, completed and on track green; submitted, due soon and expiring orange; rejected, error, overdue and expired red; other states neutral; the status text is always shown |
| 2.9 | Read-only values | Approver fields show the background tint and cannot receive input |

## 3. Icons

| # | Check | Expected |
|---|---|---|
| 3.1 | Media | All 72 files from `app/media/` imported with the exact names (36 day drawings, 36 night drawings `ic_dark_*`) |
| 3.2 | Coverage | Every navigation item, tile, command, row action, bulk action, empty state and the timeline carry their icon |
| 3.3 | Night mode | Icons switch to the night drawing and stay visible on the dark surfaces |
| 3.4 | Rendering | Icons render crisp at 20, 24 and 48 px; stroke weight is even across icons |
| 3.5 | Labelling | Icons are described as EELP equivalents in the Fluent style; replacing them with official Fluent UI System Icons follows `app/media/NOTICE.md` |

## 4. Grids and record detail

| # | Check | Expected |
|---|---|---|
| 4.1 | Saved views | Each list screen offers only the views of the user's roles (section 8.4 of the specification) |
| 4.2 | Search | Typing part of a reference narrows the grid; the count label updates |
| 4.3 | Chips | Every chip shows its count; the selected chip is filled with the accent |
| 4.4 | Sort | Every sort option reorders the grid |
| 4.5 | Clear filters | Restores the chip All, empty search and the default sort |
| 4.6 | Bulk bar | Appears when a row is selected, shows the count, and Clear selection hides it |
| 4.7 | States | Loading label while loading, error label after a failed load, empty state with icon when no row matches |
| 4.8 | Drill-down | Every Home tile and Operations overview figure opens the screen, view and chip in sections 8.2 and 8.3 |
| 4.9 | Record detail | Overview, Details, Timeline and Related tabs; the timeline is newest first; Back returns to the list |

## 5. Accessibility

| # | Check | Expected |
|---|---|---|
| 5.1 | Keyboard | Every action reachable with Tab; Enter and Space activate buttons; focus order matches reading order |
| 5.2 | Focus | A 2 px focus border (Focus token) is visible on every focused control in both themes |
| 5.3 | Screen reader | Narrator or VoiceOver announces the AccessibleLabel of every input, button, chip, row check box and gallery; decorative icons are skipped |
| 5.4 | Touch targets | At least 44 x 44 px on phone, row check boxes included |
| 5.5 | Contrast | Spot-check three day and three night pairs from section 4.6 with a contrast analyser |
| 5.6 | Status | Status is always written as text, not only shown by colour |

## 6. Content

| # | Check | Expected |
|---|---|---|
| 6.1 | Wording | Labels and messages match the specification exactly; sentence case; no abbreviations in messages |
| 6.2 | Amounts | `245.50 USD`, `1,250,000 IDR` |
| 6.3 | Dates | `dd mmm yyyy`; times `dd mmm yyyy hh:mm` |
| 6.4 | Errors | Every blocking message states what to do next; the no-manager message names the Human Resources mailbox; bulk actions report failed rows |
| 6.5 | Role visibility | Home roles, navigation and views per persona as in `tests/app_scenarios.json`; Operations overview only for EELP HR, EELP Finance, EELP Administrators; Administration only for EELP Administrators |

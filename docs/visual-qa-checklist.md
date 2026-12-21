# EELP Workplace visual QA checklist

Run this checklist after every build in Power Apps Studio, before publishing, at three window widths: 390 px (phone), 800 px (tablet) and 1366 px (desktop). Record the result per item (pass, fail with screenshot, not applicable). The checklist closes the live part of the Fluent design and responsive behaviour scores in `docs/qa-report.md`.

## 1. Layout and responsiveness

| # | Check | Expected |
|---|---|---|
| 1.1 | Navigation at 390 px | Bottom bar with five items (Home, New leave request, Expense claim, Approvals, My requests); no side rail |
| 1.2 | Navigation at 800 px | Icon rail 64 px wide; no labels; no bottom bar |
| 1.3 | Navigation at 1366 px | Rail 240 px wide with labels; the current screen is highlighted with the accent tint |
| 1.4 | Home cards | 1, 2 and 3 columns at the three widths; no card overlaps another |
| 1.5 | Forms | Fields one per row on phone, two per row on tablet and desktop |
| 1.6 | Galleries | One column on phone and tablet, two on desktop where specified |
| 1.7 | Scrolling | Content scrolls vertically; the header and the bottom bar stay in place |
| 1.8 | Text growth | With the device font enlarged, labels wrap rather than clip |
| 1.9 | Orientation | Rotating a phone or tablet keeps the layout usable |

## 2. Fluent tokens and typography

| # | Check | Expected |
|---|---|---|
| 2.1 | Font | Segoe UI everywhere; no default font remains |
| 2.2 | Type scale | Screen title 20 Semibold, section headings 16 Semibold, body 14, captions 12, metrics 28 |
| 2.3 | Colours | Only the colours in section 4.3 of the app specification; one accent colour |
| 2.4 | Spacing | Gaps and padding are 4, 8, 12, 16 or 24 px |
| 2.5 | Shape and elevation | Cards radius 8 with the regular shadow; buttons and inputs radius 4; header light shadow |
| 2.6 | Buttons | Primary filled accent; secondary outlined; danger red only for Report lost; hover and pressed states visible |
| 2.7 | Read-only values | Approver fields show the background tint and cannot receive input |

## 3. Icons

| # | Check | Expected |
|---|---|---|
| 3.1 | Media | All 18 files from `app/media/` imported with the exact names |
| 3.2 | Rendering | Icons render crisp at 20 and 24 px; stroke weight is even across icons |
| 3.3 | Meaning | Each icon matches its use in section 3.1 of the app specification |
| 3.4 | Labelling | Icons are described as EELP equivalents in the Fluent style; replacing them with official Fluent UI System Icons follows `app/media/NOTICE.md` |

## 4. Accessibility

| # | Check | Expected |
|---|---|---|
| 4.1 | Keyboard | Every action reachable with Tab; Enter and Space activate buttons; focus order matches reading order |
| 4.2 | Focus | A 2 px focus border is visible on every focused control |
| 4.3 | Screen reader | Narrator or VoiceOver announces the AccessibleLabel of every input, button and gallery; decorative icons are skipped |
| 4.4 | Touch targets | At least 44 x 44 px on phone |
| 4.5 | Contrast | Spot-check three pairs from section 4.6 with a contrast analyser |
| 4.6 | Status | Status is always written as text, not only shown by colour |

## 5. Content

| # | Check | Expected |
|---|---|---|
| 5.1 | Wording | Labels and messages match the specification exactly; sentence case; no abbreviations in messages |
| 5.2 | Amounts | `245.50 USD`, `1,250,000 IDR` |
| 5.3 | Dates | `dd mmm yyyy` |
| 5.4 | Empty states | Every list shows its empty-state message when it has no rows |
| 5.5 | Errors | Every blocking message states what to do next; the no-manager message names the Human Resources mailbox |
| 5.6 | Role visibility | Operations overview only for EELP HR, EELP Finance, EELP Administrators; Administration only for EELP Administrators |

# EELP Quality Assurance Report

Scope: Power Apps specification, Power Automate definitions, SharePoint template, Dataverse model, scripts, documentation.
Method: static validation with `tests/validate.py` (352 formula blocks, 253 controls, 3 flows, 19 flow test cases, 10 lists, 9 Dataverse tables) plus manual review. Scores are the author's honest self-assessment. Gate: **8.5 minimum per category**. A category below the gate states its exact remaining gap.

## Scoring rubric

| Score | Meaning |
|---|---|
| 9 to 10 | Verified in a live environment, no known defects, complete edge cases |
| 8.5 to 8.9 | Complete and internally verified by automated checks; not yet executed in a live environment for the parts that depend on it |
| 7 to 8.4 | Complete design with unverified platform-specific assumptions that could require rework |
| Below 7 | Incomplete or inconsistent |

No category is scored 9 or higher, because nothing has been executed in a live tenant.

## Scores

| Category | Score | Evidence | Remaining gap |
|---|---|---|---|
| Architecture | 8.6 | One schema (`tools/schema.py`) generates template, Dataverse model, flows and app spec. The validator regenerates and fails on drift. A single `varDataSource` switch and collection layer isolate screens from the connector. | Not executed end to end in a tenant. |
| Data model | 8.8 | 9 lists plus library, 56 prefixed site columns, content types without FieldRef DisplayName, list FieldRefs with DisplayName, views per list, 9 Dataverse tables with 2 relationships and identical choices. Validator checks column and choice parity. | PnP template not applied by this tooling (no PowerShell in the authoring environment); lookups are text keys on SharePoint. |
| App UX | 8.5 | Six screens, balance, overlap, duplicate, date and manager validation; concurrency check on decisions; `IfError` plus `Notify` on every write and refresh; empty states; acceptance test table. | Assets, visitors and document approvals have no creation screens; the formulas have not been entered in Studio. |
| Fluent design | 8.3 | Complete token set (12 colours, 5-step Fluent typography scale, 4 px spacing, radius, stroke, elevation, icon sizes). Contrast table recomputed by the validator: 14 pairs, all at or above 4.5:1 text and 3:1 borders; input borders moved to `StrokeAccessible` (6.19:1) after review. Touch targets 44 px on phone and 40 px otherwise. Per screen: Creator Kit component mapping row and AccessibleLabel, TabIndex and focus order for every interactive control, validated against the control tables. Named Fluent icon per control. | Below gate. Creator Kit property names are mapped by intent and not confirmed against an installed Creator Kit release; the app has not been built or visually reviewed in Studio; Fluent SVG icons are imported manually. Closing the gap requires building the app and a visual and screen reader review. |
| Responsive behavior | 8.5 | Root vertical container, horizontal and vertical containers with wrap, no X or Y on main layout, breakpoints at 640 and 1024 through `App.Width`, bottom navigation on phone, icon rail on tablet, labelled rail on desktop, `WrapCount` and width formulas per breakpoint. | Container property names and wrap behaviour need confirmation in Studio; validated structurally only. |
| Flow logic | 8.4 | Trigger conditions, `Scope_Main`, `Scope_Catch` (Failed and TimedOut), error status update, administrator email and `Terminate` Failed in all three flows. Exponential retry (4 attempts) on every SharePoint and Outlook action; approval action has no retry to prevent duplicate approvals. Single-run trigger concurrency and single-repetition loop. `Flow Stage` loop guard. Idempotency check before task creation. Environment variables for site, 9 lists, mailboxes, threshold. 19 synthetic test cases in `flow/test-cases.json`: the validator evaluates every trigger condition against each case (including 6 loop-guard and filter cases) and checks the named actions and choice values exist. Deployment guide with connection references, approval configuration, rollback. | Below gate. Connector operation identifiers and parameter names remain hand-authored and unconfirmed; action-level behaviour (balance arithmetic, email content, approval outcome handling) is checked only by review, not by execution; no run history exists. Closing the gap requires importing the flows and executing the 19 cases. |
| Documentation | 8.7 | README with architecture diagram, module table, data source section, deployment steps, limits and AI disclosure; Indonesian manual in formal register; naming conventions; Dataverse migration guide; app specification with acceptance tests. | The manual has not had a native-speaker review. |

## Gate result

Five categories meet 8.5. Fluent design (8.3, raised from 8.0) and Flow logic (8.4, raised from 8.0) remain below the gate. The added evidence is real but static: the remaining gaps depend on building the app and running the flows in a Power Platform environment, which was not available. The scores are stated as measured.

## Automated checks (tests/validate.py)

- Regeneration drift between `tools/schema.py` and the generated artefacts.
- Template: well-formed XML, required lists and library folders, `Eelp` prefix, no built-in name clashes, FieldRef rules, view field validity.
- Flows: trigger condition, scopes, terminate, catch actions, retry policies, environment variables, idempotency check, known lists, columns and choice values; simulated trigger evaluation of 19 test cases.
- Dataverse: same lists, columns and choices as SharePoint; relationships; mapping row count.
- App spec: contrast ratios recomputed, accessibility and Creator Kit mapping tables per screen, known lists, columns, quoted names and logical names; collections; `varDataSource` switch on every connector reference and every Patch; balanced brackets; unique control names and valid parents; navigation targets; icon registry; responsive containers, breakpoints and Fluent icons on every screen.
- Scripts and repository: required parameters, no secrets or credential patterns, no SPFx directory, no unprofessional wording.
- Documentation: required sections, QA categories and gate.

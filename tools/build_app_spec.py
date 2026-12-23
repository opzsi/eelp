"""Generates the EELP canvas app specifications from tools/schema.py.

app/app-spec.md             combined specification, one varDataSource switch (SharePoint default, Dataverse alternative)
app/app-spec-sharepoint.md  SharePoint-only build (no Dataverse reference)
app/app-spec-dataverse.md   Dataverse-only build (no SharePoint reference)
app/theme/fluent-tokens.json  Fluent design tokens (day and night) used by App.OnStart
Screens bind only to collections in all three; only the loaders and the write formulas differ.
Modules by responsibility: app_context (mode, constants, icons, tokens), app_data (sources and loaders), app_controls
(control model, shell, grid, panel), app_formulas (write formulas, record detail, OnStart), app_screens (screens, module
map, drill-down), app_theme (presets, contrast). This module emits the documents (generate) and keeps the entry point build_all(out)."""
import json, os, re
import app_context as appctx
from app_screens import *  # noqa: F401,F403
from app_theme import *  # noqa: F401,F403
from app_theme import _lum  # noqa: F401  (kept importable as before)

SCREEN_SECTION = 9  # "## 9. Screens", screens are "### 9.<n> <title> (`scr...`)"


def resolve(formula):
    table = {"@RELOAD": reload_formula(), "@LEAVE_SUBMIT": leave_submit(), "@EXPENSE_SUBMIT": expense_submit(),
             "@CANCEL_LEAVE": cancel("Leave Requests", CANCEL_LEAVE_WHEN, ["colLeaveRequests", "colOrgLeave"], "leave request",
                                     '" & If(ThisItem.Status = "Approved", " Your balance will be restored within a few minutes.", "") & "'),
             "@CANCEL_CLAIM": cancel("Expense Claims", CANCEL_CLAIM_WHEN, ["colExpenseClaims", "colOrgExpenses"], "expense claim"),
             "@CANCEL_NEWHIRE": cancel("New Hire Requests", CANCEL_NEWHIRE_WHEN, ["colNewHires", "colOrgNewHires"], "new hire request"),
             "@CANCEL_VISIT": cancel("Visitors", CANCEL_VISIT_WHEN, "colVisitors", "visit", upd='{Status: "Cancelled"}', subject='"The visit of " & ThisItem.VisitorName'),
             "@SUBMIT_DRAFT_LEAVE": submit_draft("Leave Requests", ["colLeaveRequests", "colOrgLeave"], "leave request", '{Status: "Submitted", Stage: "Not Started", ModifiedOn: Now()}'),
             "@SUBMIT_DRAFT_CLAIM": submit_draft("Expense Claims", ["colExpenseClaims", "colOrgExpenses"], "expense claim", '{Status: "Submitted", Stage: "Not Started", ModifiedOn: Now()}'),
             "@SUBMIT_DRAFT_NEWHIRE": submit_draft("New Hire Requests", ["colNewHires", "colOrgNewHires"], "new hire request", '{Status: "Submitted", ModifiedOn: Now()}'),
             "@NEWHIRE_SUBMIT": newhire_submit(), "@SAVE_TASK": save_task("ddTaskStatus_Ob", ["colTasks", "colOrgTasks"]),
             "@SAVE_JOURNEY_TASK": save_task("ddJourneyTaskStatus_Jn", ["colTasks", "colOrgTasks", "colJourneyTasks"]), "@ASSIGN_ASSET": assign_asset(),
             "@RETURN_ASSET": close_assignment("Returned", '"Returned on " & Text(varToday, "yyyy-mm-dd") & ". Condition: " & Coalesce(Trim(txtReturnNote_As.Text), "not stated")', "returned", "return"),
             "@LOST_ASSET": close_assignment("Lost", '"Reported lost by " & varUserEmail & " on " & Text(varToday, "yyyy-mm-dd")', "lost", "loss"),
             "@REGISTER_VISITOR": register_visitor(),
             "@VISITOR_ARRIVE": visitor_move("Checked In", [("EelpArrivalTime", "Now()", "v"), ("EelpBadgeNumber", "Trim(txtBadge_Vs.Text)", "v")], "arrived"),
             "@VISITOR_DEPART": visitor_move("Checked Out", [("EelpDepartureTime", "Now()", "v")], "departed"),
             "@DOC_SUBMIT": doc_submit(), "@ACKNOWLEDGE": acknowledge(),
             "@QD_APPROVE": queue_decision("Approve"), "@QD_REJECT": queue_decision("Reject"), "@QD_DELEGATE": queue_decision("Delegate"),
             "@QD_APPROVE_ROW": queue_decision("Approve", "ThisItem"), "@QD_BULK_APPROVE": bulk_decision("Approve"), "@QD_BULK_REJECT": bulk_decision("Reject"), "@QD_BULK_DELEGATE": bulk_decision("Delegate")}
    return table.get(formula, formula)


DERIVED_COLLECTIONS = [  # built in the app, not loaded from a source
    ("colThresholds", "Code, Receipt, Finance", "App.OnStart, from `eelp_ExpenseThresholds` through EELP Get User Context"),
    ("colNavItems", "Key, Label, Section, SectionStart, Icon, IconDark, Primary, Show", "App.OnStart and Refresh: permitted navigation items"),
    ("colViews", "Screen, Label, Show", "App.OnStart and Refresh: saved views the user's roles permit (section 8.4)"),
    ("colPersonas", "Value, Show", "App.OnStart and Refresh: home page roles of the user"),
    ("colRecent", "Module, Ref, Status, ModifiedOn", "Home OnVisible"),
    ("colMyWork", "Kind, Module, Ref, Title, Status, Due, ModifiedOn, Target, View", "Home and My work OnVisible"),
    ("colSelected", "Screen, ItemId, Ref, Email", "Row selection for bulk actions (check box in the grid row)"),
    ("colRecordFields", "Section, Label, Value", "Open record: Details tab"),
    ("colTimeline", "When, Event, Actor, Detail", "Open record: audit timeline"),
    ("colRelated", "Label, Detail, Status", "Open record: Related tab"),
    ("colJourneyTasks", "Onboarding Tasks columns", "Onboarding journey OnVisible"),
    ("colDiag", "Name, Rows, Audience", "Administration OnVisible"),
    ("colBulkFailed", "ItemId", "Bulk actions: rows whose write failed"),
    ("colBulkSkipped", "ItemId", "Bulk decisions: selected tasks skipped because they are decided, have a pending decision or are not assigned to the user"),
    ("colBulkVisitors", "Screen, ItemId, Ref, Email", "Check out selected: snapshot of the selected visitors who are checked in"),
    ("colBulkDocuments", "Document Approvals columns", "Acknowledge selected: snapshot of the selected approved documents not yet acknowledged"),
]


def write_tokens(out):
    d = os.path.join(out, "app", "theme")
    os.makedirs(d, exist_ok=True)
    doc = {"description": "GENERATED by tools/build.py from tools/app_context.py. Fluent 2 design tokens of the EELP canvas app; App.OnStart sets varThemeLight, varThemeDark and varSpacing from these values. "
                          "Light values follow webLightTheme, dark values webDarkTheme equivalents; tests/validate.py checks every contrast pair.",
           "color": {n: {"day": l, "night": d_, "role": r} for n, l, d_, r in TOKENS},
           "spacing": dict(SPACING), "radius": dict(RADIUS),
           "typography": [{"style": a, "size": b, "lineHeight": c, "weight": d_, "preset": e} for a, b, c, d_, e in TYPE_RAMP],
           "font": "Segoe UI", "breakpoints": {"phone": BP_PHONE, "tablet": BP_TABLET}, "detailPanelWidth": PANEL_WIDTH}
    with open(os.path.join(d, "fluent-tokens.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)
        fh.write("\n")


def gate_text(g):
    return {"true": "everyone", "varIsManager": "EELP Managers (and EELP HR)", "varIsHr || varIsAdministrator": "EELP HR, EELP Administrators",
            "varIsFinance || varIsAdministrator": "EELP Finance, EELP Administrators", "varIsAdministrator": "EELP Administrators",
            "varCanViewOperations": "EELP HR, EELP Finance, EELP Administrators", "varIsManager || varIsHr || varIsAdministrator": "EELP Managers, EELP HR, EELP Administrators"}.get(g, g)


def generate():
    out = []
    w = lambda s="": out.append(s)
    code = lambda s: (w("```powerfx"), w(s.strip("\n")), w("```"))
    build_screens()
    for sc in SCREENS:
        for c in sc["controls"]:
            c.props = [(p, resolve(f)) for p, f in c.props]
    variant = sel("combined (SharePoint default, Dataverse alternative)", "SharePoint", "Dataverse")
    w("# %s canvas app specification: %s build" % (APP_NAME, variant))
    w()
    w("Application: **%s** (canvas app, responsive, enterprise release %s). Generated by `tools/build.py` from `tools/schema.py` and `tools/app_*.py`; do not edit by hand." % (APP_NAME, SOLUTION_VERSION))
    w()
    w("Release 1.3 rebuilds the app as an enterprise workspace: an application shell (header, breadcrumb, command bar, left navigation for every module, right detail panel, day and night themes), "
      "a role-based home, a unified My work list and approvals inbox, operable grids (search, filter chips, saved views, sort, status pills, bulk actions, empty, loading and error states), "
      "KPI drill-down from every figure to the filtered list, and a record detail with an audit timeline for every module. Section 8 maps every module to its list, detail and form screens.")
    w()
    if appctx.MODE == "ALL":
        w("This specification contains both data sources behind one `varDataSource` switch. Two single-source builds are generated from the same model: "
          "`app/app-spec-sharepoint.md` and `app/app-spec-dataverse.md`. Screens, controls, collections and validation are identical in all three; only the loaders and the write formulas differ.")
    elif appctx.MODE == "SP":
        w("This build uses SharePoint Online lists only. Screens bind to collections; the loaders and the write formulas use the lists in section 3.")
    else:
        w("This build uses Microsoft Dataverse tables only. Screens bind to collections; the loaders and the write formulas use the tables in section 3.")
    w()
    w("No SPFx: the app is a canvas app with native and modern controls only.")
    w()
    w("## 1. Naming conventions")
    w()
    w("| Object | Convention | Example |\n|---|---|---|\n| Screen | `scr` + PascalCase | `scrManagerApprovals` |\n| Control | type prefix + PascalCase name + `_` + screen suffix | `btnLeaveSubmit_Lv` |\n"
      "| Prefixes | `con` container, `gal` gallery, `lbl` label, `txt` text input, `dd` dropdown, `dp` date picker, `cmb` combo box, `chk` check box, `att` attachments, `rdo` radio, `btn` button, `ico` Fluent icon image | `attReceipt_Ex` |\n"
      "| Screen suffixes | %s | `galGrid_Ap` |\n"
      "| Collection | `col` + PascalCase; `colOrg*` for organisation collections | `colLeaveRequests`, `colOrgLeave` |\n| Variable | `var` + PascalCase; `varView_<suffix>`, `varChip<grid>_<suffix>`, `varSearch_<suffix>` per list screen | `varManagerEmail`, `varChip_Le` |"
      % ", ".join("`%s` %s" % (sc["s"], sc["title"]) for sc in SCREENS))
    w()
    w("User-facing text: formal business English, sentence case for labels and buttons, Title Case only for list, table and screen names. Every message states what happened and what to do next. "
      "Amounts follow the currency rule: ISO 4217 code after the amount, two decimals, no decimals for IDR (`Text(Amount, If(CurrencyCode = \"IDR\", \"#,##0\", \"#,##0.00\")) & \" \" & CurrencyCode`). Dates display as `dd mmm yyyy`.")
    w()
    w("## 2. Application settings")
    w()
    w("| Setting | Value |\n|---|---|\n| Name | %s |\n| Format | Tablet, 1366 x 768 design size |\n| Scale to fit | Off |\n| Lock aspect ratio | Off |\n| Lock orientation | Off |\n"
      "| Data row limit | 2000 |\n| Formula-level error management | On |\n| Modern controls and themes | On (required for the modern Attachments control) |\n| Start screen (`App.StartScreen`) | `scrHome` |\n| Font | Segoe UI |" % APP_NAME)
    w()
    w("## 3. Data sources, flows and media")
    w()
    w("| Item | Add to the app |\n|---|---|")
    if appctx.MODE in ("ALL", "SP"):
        w("| SharePoint Online (site `%s`, example value) | %s |" % (SITE_URL_EXAMPLE, ", ".join("`%s`" % sp_list(l["title"]) for l in LISTS)))
    if appctx.MODE in ("ALL", "DV"):
        w("| Microsoft Dataverse | %s |" % ", ".join("`%s`" % dv_table(l["title"]) for l in LISTS))
    w("| Office 365 Users | `Office365Users` (manager lookup, people search) |")
    w("| Power Automate | `EELPGetUserContext`, `EELPAttachFile`, `EELPRequestAction`, `EELPSubmitDocument` (add from the Power Automate pane after importing the flows) |")
    w()
    w("Release 1.3 adds the source Document Acknowledgements (read-and-acknowledge per user and document version), which the app writes directly, and three Approval Queue columns for in-app decisions "
      "(Requested Decision, Delegate Email, plus Decision Comment, Decision By, Decision On and Audit Note on the queue). The five approval flows no longer wait on Microsoft Approvals: they record decisions on the Approval Queue (section 8.6).")
    w()
    if appctx.MODE == "ALL":
        w("Licensing consequence: the SharePoint build uses only connectors included with Microsoft 365 for the app user. Adding Dataverse tables makes the app a premium app: "
          "every user then needs a Power Apps Premium (or per-app) licence, whether or not `varDataSource` selects Dataverse. Build from `app/app-spec-sharepoint.md` when Dataverse is not licensed.")
    elif appctx.MODE == "SP":
        w("Licensing: SharePoint, Office 365 Users and Power Automate flows called from the app with standard connectors are included with Microsoft 365 licences for the app user.")
    else:
        w("Licensing: Dataverse tables make this a premium app. Every user needs a Power Apps Premium or per-app licence.")
    w()
    w("### 3.1 Fluent icon registry")
    w()
    w("The %d icons are bundled as SVG files in `app/media/`, each in a day drawing (`ic_<name>_24_regular`, strokes `#242424`) and a night drawing (`ic_dark_<name>_24_regular`, strokes `#FFFFFF`). "
      "Every Image control shows `If(varDark, <night>, <day>)`. They are EELP equivalents drawn on the Fluent 24 px Regular grid; "
      "they are not official Microsoft assets. `app/media/NOTICE.md` states their origin, the MIT licence and how to replace them with the official Microsoft Fluent UI System Icons (same file names). "
      "Import every file under Media; the native fallback applies only when SVG import is blocked by policy (set the fallback icon `Color` to `varTheme.Text`)." % len(ICONS))
    w()
    w("| Icon | Day media | Night media | Native fallback | Used for |\n|---|---|---|---|---|")
    for k, (m, fb, use) in ICONS.items():
        w("| `%s` | `%s` | `%s` | `%s` | %s |" % (k, m, dark(m), fb, use))
    w()
    w("## 4. Responsive design system")
    w()
    w("### 4.1 Breakpoints")
    w()
    w("| Breakpoint | Width | Navigation | Grids | Detail panel | Forms |\n|---|---|---|---|---|---|\n| Phone | `App.Width < varBreakpointPhone` (%d) | Bottom navigation, five primary items, 56 px | Row fields stack, column header hidden | Not shown: selecting a row opens the record detail | 1 column |\n"
      "| Tablet | %d to %d | Navigation rail, icons only, 64 px | Column header shown | Shown, %d px | 2 columns |\n| Desktop | `App.Width >= varBreakpointTablet` (%d) | Navigation with section captions and labels, 248 px | Column header shown | Shown, %d px | 2 columns |"
      % (BP_PHONE, BP_PHONE, BP_TABLET - 1, PANEL_WIDTH, BP_TABLET, PANEL_WIDTH))
    w()
    w("### 4.2 Layout rules")
    w()
    w("- Application shell on every screen: a **vertical container** root (`conRoot_<suffix>`) holds the header (`conHeader_`: screen icon, app name, title, day and night switch, user and home role), "
      "the command bar (`conCommand_`: breadcrumb `Home / section / page`, the screen commands, Refresh), the shell (`conShell_`: left navigation `galSideNav_`, scrolling content `conContent_`, right detail panel `conPanel_` on list screens) and the phone bottom navigation. No main layout control uses X or Y.")
    w("- Left navigation lists every module the user may use, grouped in sections (Workspace, Requests, Operations, Insights and administration). The selected item uses the `Selected` token and semibold accent text.")
    w("- List screens: a saved-view selector (`conViewBar_`), then one or more operable grids (`conGrid<grid>_`): toolbar (search, sort, clear filters), filter chips with counts, record count, bulk bar while rows are selected, column header, rows with a status pill and row actions, and empty, loading and error states.")
    w("- Content is a scrolling **vertical container**. Card and tile groups are **horizontal containers** with `LayoutWrap = true` and a width formula per breakpoint (`COLS4`, `COLS3`, `COLS2`).")
    w("- Padding and gaps use the 4 px grid only: 4, 8, 12, 16, 24, 32 (`varSpacing`). Gallery columns use `WrapCount` per breakpoint.")
    w()
    for nm, fx in (("COLS4", COLS4), ("COLS3", COLS3), ("COLS2", COLS2)):
        w("`%s`:" % nm)
        code(fx)
    w()
    w("### 4.3 Fluent design tokens")
    w()
    w("All colour, spacing and radius tokens live in `varThemeLight`, `varThemeDark` (the active one in `varTheme`) and `varSpacing`, set in `App.OnStart` from `app/theme/fluent-tokens.json`. "
      "The day and night switch in the header sets `varDark` and `varTheme`. No control uses a literal colour, size or spacing outside these tables.")
    w()
    w("| Token | Day | Night | Role |\n|---|---|---|---|")
    for n, l, d_, r in TOKENS:
        w("| `%s` | `%s` | `%s` | %s |" % (n, l, d_, r))
    w()
    w("| Fluent style | Size / line | Weight | Preset |\n|---|---|---|---|")
    for a, b, c_, d_, e in TYPE_RAMP:
        w("| %s | %d / %d | %s | %s |" % (a, b, c_, d_, ", ".join("`%s`" % x.strip() if x.strip().startswith("Label") else x.strip() for x in e.split(","))))
    w()
    w("| Token | Value |\n|---|---|\n| Spacing | `varSpacing`: %s |\n| Corner radius | %s |\n| Stroke width | 1 default, 2 focus |\n"
      "| Elevation | `DropShadow.Light` header, `DropShadow.Regular` cards, tiles and detail panel, none for navigation and inputs |\n| Icon size | 24 px navigation, header, tiles; 20 px actions; 48 px empty states |\n| Motion | `ScreenTransition.None` |"
      % (", ".join("%s %d" % x for x in SPACING), ", ".join("%s %d" % x for x in RADIUS)))
    w()
    w("### 4.4 Component choice")
    w()
    w("The build baseline is native and modern Power Apps controls styled with the tokens above. Creator Kit components are listed only as optional alternatives by component name, "
      "taken from the Creator Kit components overview (learn.microsoft.com/power-platform/guidance/creator-kit/components). Their property names could not be confirmed against Microsoft documentation "
      "while this release was prepared, so no property mapping is given; anyone substituting a component confirms its properties in the installed Creator Kit version and repeats the visual checklist in `docs/visual-qa-checklist.md`.")
    w()
    w("| Control type | Optional Creator Kit component | Baseline |\n|---|---|---|")
    for k_, (a_, b_) in CK.items():
        w("| %s | %s | %s |" % (k_, a_, b_))
    w()
    w("### 4.5 Style presets")
    w()
    for pn, pl in PRESETS:
        w("#### Preset `%s`" % pn)
        w()
        for pp, ff in pl:
            w("- **%s**: `%s`" % (pp, ff))
        w()
    w("### 4.6 Accessibility requirements")
    w()
    w("| Requirement | Standard | Implementation |\n|---|---|---|\n| Text contrast | WCAG 2.2 AA, 4.5:1 | Ratios below, computed from the tokens, day and night |\n| Non-text contrast | WCAG 2.2 AA, 3:1 | Input borders `StrokeAccessible`; focus 2 px `Focus` |\n"
      "| Touch targets | 44 x 44 px phone, 40 x 40 px otherwise | Button and input preset heights; row check boxes 44 x 44; navigation rows 48 px or more |\n| Keyboard | All actions by Tab, Enter, Space | Decorative icons TabIndex -1 |\n"
      "| Screen reader | `AccessibleLabel` on every interactive control | Tables per screen |\n| Colour independence | WCAG 1.4.1 | Status pills always show the status as text |\n| Errors | WCAG 3.3.1, 3.3.3 | Inline error label plus `Notify` with the corrective action |\n| Language | Formal English | All labels and messages |")
    w()
    w("| Pair | Foreground | Background | Ratio | Requirement |\n|---|---|---|---|---|")
    for n_, f_, b_ in PAIRS:
        need = 3.0 if "border" in n_ else 4.5
        w("| %s | `%s` | `%s` | %.2f:1 | %.1f:1 |" % (n_, f_, b_, contrast(f_, b_), need))
    w()
    w("## 5. Collections")
    w()
    w("All screens bind to these collections only. Column names are identical for every data source. Organisation collections load only for the roles whose permissions already allow reading every item; the gate saves load time, the permissions protect the data.")
    w()
    w("| Collection | Columns | Loaded from | Loaded for |\n|---|---|---|---|")
    for n, t, g, f, cols, aud in COLLECTIONS:
        w("| `%s` | %s | %s | %s |" % (n, ", ".join(collection_columns(n)), t, aud))
    for n, cols, how in DERIVED_COLLECTIONS:
        w("| `%s` | %s | built in the app | %s |" % (n, cols, how))
    w()
    w("## 6. App object")
    w()
    w("**App.OnStart**:")
    code(onstart())
    w()
    w("Approver rule: no screen has an input for a manager or approver. The leave, expense and new hire approver is `varManagerEmail` from `Office365Users.ManagerV2`, shown read-only; "
      "the document approver comes from the approval matrix, shown read-only. When no manager is recorded, submission is blocked with a message that names the Human Resources mailbox from the `eelp_HumanResourcesMailbox` environment variable. "
      "Each approval flow re-reads the manager with Get manager (V2) and stops a request whose recorded approver differs, with status Error and an audit note.")
    w()
    w("Role gates: `varIsHr`, `varIsFinance`, `varIsAdministrator`, `varIsManager` and `varCanViewOperations` are set in `App.OnStart` from EELP group membership returned by `EELPGetUserContext`. "
      "They choose the home page role, the navigation items, the saved views and the organisation collections. They only hide; list and table permissions protect the data.")
    w()
    w("User context failure: when `EELPGetUserContext` fails, returns nothing or returns status Error, `varContextLoaded` is false, no role is granted, configuration falls back to the defaults in `App.OnStart`, "
      "Home shows `varContextError` (`lblContextError_Hm`), and Refresh (`btnRefresh_<suffix>` on every screen) runs the flow again and rebuilds the navigation, the views and the home roles.")
    w()
    w("## 7. Data source")
    w()
    if appctx.MODE == "ALL":
        w("`varDataSource` in `App.OnStart` is the single switch: `\"SharePoint\"` (default) or `\"Dataverse\"`.")
        w()
        w("1. Import the Dataverse solution (`dataverse/solution/`, see `dataverse/migration-guide.md`) and migrate the data.")
        w("2. Add the Dataverse tables in section 3. Display names must match exactly.")
        w("3. Change the first statement of `App.OnStart` to `Set(varDataSource, \"Dataverse\");`, run OnStart, open Administration and confirm `Data source: Dataverse`.")
        w("4. Turn off the SharePoint flows and turn on the Dataverse flows from `flow/dataverse/` (same display names, so the app's flow calls do not change).")
        w("5. Run the acceptance tests in section 10 and publish.")
        w()
        w("For a single-source app without the unused connector, build from `app/app-spec-sharepoint.md` or `app/app-spec-dataverse.md` instead.")
    else:
        w("This build has a single data source. The combined specification `app/app-spec.md` describes the switchable build.")
    w()
    # ---------------------------------------------------------------- 8. application map
    w("## 8. Application map")
    w()
    w("### 8.1 Module map")
    w()
    w("Every business module has a list screen (operable grid), a record detail and a form. `tests/validate.py` checks each row against the screens in section 9.")
    w()
    w("| Module | List screen | Detail screen | Form screen | Open control | Form command |\n|---|---|---|---|---|---|")
    for mod, ls, ds, fs, oc, fc in MODULES:
        w("| %s | `%s` | `%s` | %s | `%s` | %s |" % (mod, ls, ds, "`%s`" % fs if fs else "none: " + FORM_NOTE[mod], oc, "`%s`" % fc if fc else "none"))
    w()
    w("### 8.2 Navigation and role matrix")
    w()
    w("| Navigation item | Screen | Section | Shown to | Phone bottom navigation |\n|---|---|---|---|---|")
    for k, l, ic, scr_, v, p, sec in NAV:
        w("| %s | `%s` | %s | %s | %s |" % (l, scr_, sec, gate_text(v), "yes" if p else "no"))
    w()
    w("Home page roles (`colPersonas`, chosen by `varPersona`; a user with several roles switches with the chips on Home): Employee (everyone), Manager (`varIsManager`), Human Resources (`varIsHr`). The default is the highest role.")
    w()
    w("| Home role | Tile | Opens screen | View | Filter chip |\n|---|---|---|---|---|")
    for persona, cap, tgt, view, chip in HOME_TILES:
        w("| %s | %s | `%s` | %s | %s |" % (persona, cap, {v: k for k, v in SCREEN_SUFFIX.items()}[tgt], view, chip))
    w()
    w("### 8.3 KPI drill-down")
    w()
    w("Every Operations overview figure (`galCounters_Db`, one per row of `COUNTERS` in `tools/flows_maintenance.py`) opens its list with a saved view and a filter chip preselected: "
      "`varDrill` carries the target, the target screen applies it once in OnVisible. The Operations Counters audience decides who sees the figure; the view gate decides who sees the rows.")
    w()
    w("| KPI (Operations Counters) | Audience | Opens screen | View | Filter chip |\n|---|---|---|---|---|")
    for row in COUNTERS:
        tgt, view, chip = DRILL[row[1]]
        w("| %s | %s | `%s` | %s | %s |" % (row[1], row[6], {v: k for k, v in SCREEN_SUFFIX.items()}[tgt], view, chip))
    w()
    w("### 8.4 Saved views")
    w()
    w("| Screen | View | Shown to |\n|---|---|---|")
    for s_, vs in VIEWS.items():
        for lab, gate in vs:
            w("| `%s` | %s | %s |" % ({v: k for k, v in SCREEN_SUFFIX.items()}[s_], lab, gate_text(gate)))
    w()
    w("### 8.5 Grids")
    w()
    w("| Screen | Grid | Title | Columns | Filter chips | Sort options | Bulk actions |\n|---|---|---|---|---|---|---|")
    for (s_, k_), gd in GRIDS.items():
        w("| `%s` | `%s` | %s | %s | %s | %s | %s |" % ({v: k for k, v in SCREEN_SUFFIX.items()}[s_], gd["gallery"], gd["title"], ", ".join(gd["columns"]), ", ".join(gd["chips"]), ", ".join(gd["sorts"]), "yes" if gd["bulk"] else "no"))
    w()
    w("### 8.6 In-app decisions on the Approval Queue")
    w()
    w("| Step | Where | What happens |\n|---|---|---|")
    for a_, b_, c_ in [
        ("1. Task created", "Approval flow", "One Approval Queue item per approver, Contribute grant to the approver, Decision requested email with the app link; 7 day deadline."),
        ("2. Decision recorded", "App (Approvals screen)", "Fresh read of the item; refused when it is closed, a decision is pending, or the user is not the approver or delegate, EELP HR or EELP Administrators. Reject needs a reason; delegate needs a colleague other than the user and the submitter. The app writes Requested Decision (Approve, Reject, Delegate), Decision Comment and Delegate Email. Bulk approve and bulk reject repeat the checks per row and count skipped and failed rows."),
        ("3. Decision applied", "Approval flow, every 15 minutes", "Reads every item of the stage. A request counts only when the Editor of the item is the approver or delegate, or a direct member of EELP HR or EELP Administrators; otherwise Requested Decision becomes Refused, the audit note says why and the requester and the EELP Administrators mailbox are emailed. The first valid decision wins; later requests are ignored."),
        ("4. Delegation", "Approval flow", "Approver Email becomes the delegate, Contribute grant, email to the delegate; Requested Decision becomes Processed; the stage keeps its deadline."),
        ("5. Outcome", "Approval flow", "Requested Decision Processed, Decision By and Decision On on the deciding item; every item of the stage closed Approved or Rejected (Expired at the deadline, then escalation); the request is updated as before (balance, payment, tasks) and the requester is emailed."),
        ("6. Audit", "Record detail", "Timeline events from the queue: requested, decided (with decider and comment), delegated and refused (audit note)."),
    ]:
        w("| %s | %s | %s |" % (a_, b_, c_))
    w()
    w("Simulator scenarios QD-01 to QD-11 in `flow/test-cases.json` cover approve, reject with and without a reason, delegate, bulk, unauthorized and forged writers, a double decision, an HR decision, a two-stage expense and a bulk delegation.")
    w()
    # ---------------------------------------------------------------- 9. screens
    w("## %d. Screens" % SCREEN_SECTION)
    w()
    for sc in SCREENS:
        w("### %d.%d %s (`%s`)" % (SCREEN_SECTION, sc["code"], sc["title"], sc["name"]))
        w()
        w("**Purpose:** %s" % sc["purpose"])
        w()
        w("**Screen type:** %s. **Navigation item:** %s." % (sc["kind"], NAV_LABEL[sc["nav"]] if sc["nav"] else "none (opened from a list)"))
        w()
        w("**Fluent icon (header and navigation):** `%s` (`%s`, night `%s`)." % (sc["icon"], ICONS[sc["icon"]][0], dark(ICONS[sc["icon"]][0])))
        w()
        w("| Breakpoint | Behaviour |\n|---|---|\n| Phone (< %d) | %s |\n| Tablet (%d to %d) | %s |\n| Desktop (>= %d) | %s |" % (BP_PHONE, sc["bp"][0], BP_PHONE, BP_TABLET - 1, sc["bp"][1], BP_TABLET, sc["bp"][2]))
        w()
        w("**%s.OnVisible**" % sc["name"])
        code(sc["onvisible"])
        w()
        w("**Controls** (create in this order; parents first; Horizontal container and Vertical container are the layout primitives):")
        w()
        w("| # | Control | Type | Parent | Preset | Layout notes | Fluent icon (native fallback) |\n|---|---|---|---|---|---|---|")
        for i_, c in enumerate(sc["controls"], 1):
            ic = "`%s` (`%s`)" % (c.icon, ICONS[c.icon][1]) if c.icon in ICONS else (c.icon or "")
            w("| %d | `%s` | %s | `%s` | %s | %s | %s |" % (i_, c.name, c.type, c.parent, "`%s`" % c.preset if c.preset else "", c.layout, ic))
        w()
        w("**Component choice** (baseline control and optional Creator Kit component):")
        w()
        w("| Control | Optional Creator Kit component | Baseline |\n|---|---|---|")
        for c in sc["controls"]:
            if c.type in CK:
                w("| `%s` | %s | %s |" % (c.name, CK[c.type][0], CK[c.type][1]))
        w()
        w("**Accessibility**:")
        w()
        w("| Order | Control | AccessibleLabel | TabIndex | Minimum target |\n|---|---|---|---|---|")
        order = 0
        for c in sc["controls"]:
            pre = re.match(r"[a-z]+", c.name).group(0)
            if pre == "ico":
                w("| - | `%s` | none (decorative) | -1 | not focusable |" % c.name)
            elif pre == "btn" and dict(c.props).get("Visible") == "false":
                continue
            elif pre in ("btn", "dd", "dp", "txt", "rdo", "cmb", "chk", "att"):
                order += 1
                lab = c.aria or dict(c.props).get("Text", '"%s"' % c.name).strip('"')
                w("| %d | `%s` | \"%s\" | 0 | 44 x 44 phone, 40 x 40 otherwise |" % (order, c.name, lab.replace('"', "'")))
            elif pre == "gal":
                order += 1
                w("| %d | `%s` | \"%s\" | 0 | template row at least 48 high |" % (order, c.name, c.aria or c.name))
        w()
        w("Focus order follows the order column, matching the visual reading order. The visible focus indicator is the 2 px `Focus` border from the presets.")
        w()
        w("**Properties**")
        w()
        for c in sc["controls"]:
            if not c.props:
                continue
            w("#### `%s` (%s)" % (c.name, c.type))
            w()
            for pn_, pf in c.props:
                w("**%s**" % pn_)
                code(pf)
            w()
    w("## 10. Acceptance tests")
    w()
    w("| # | Test | Expected result |\n|---|---|---|")
    tests = [
        ("Sign in as a user whose manager is not recorded in the directory and open New leave request.", "Submit is disabled and the message names the Human Resources mailbox. No input for a manager exists on any screen."),
        ("Resize the window below %d px, between %d and %d px, and above %d px." % (BP_PHONE, BP_PHONE, BP_TABLET - 1, BP_TABLET), "Bottom navigation, icon rail and labelled navigation appear in turn; the detail panel appears from %d px; tiles use 1, 2 and 4 columns." % BP_TABLET),
        ("Select Night mode in the header, then Day mode.", "Every screen, icon and status pill switches theme; text stays readable (section 4.6 pairs)."),
        ("Sign in as a member of EELP Employees only.", "Home shows the Employee tiles; Operations overview, Onboarding and Administration are not in the navigation; opening those screens by deep link returns to Home; no organisation view is offered."),
        ("Sign in as a member of EELP Managers and EELP HR.", "Home offers the chips Employee, Manager and Human Resources and opens on Human Resources; each chip shows its own tiles."),
        ("On Home, select View on every tile.", "Each tile opens its screen with the view and filter chip in section 8.2; the count on the chip matches the tile."),
        ("As EELP HR, open Operations overview and select every figure.", "Each figure opens the list, view and chip in section 8.3; the grid row count matches the figure after a refresh."),
        ("Sign in as EELP Finance and open Operations overview.", "Only Finance figures; each opens Expenses, view All claims, with the matching chip."),
        ("In every list screen type part of a reference in Search, select a chip, change the sort, then select Clear filters.", "The grid narrows, the count label updates, the chip shows its count, the sort applies; Clear filters restores All and the default sort."),
        ("Disconnect the network and select Refresh on a list screen.", "The loading label shows while loading, then the error label and an error notification name the EELP Administrators group; Administration shows the error text."),
        ("Select a row on a desktop-width list.", "The right detail panel opens with the summary and actions; Close panel hides it. On phone width, selecting a row opens the record detail."),
        ("Open a leave request record and select each tab.", "Overview shows the next step and key facts; Details lists every field; Timeline lists creation, approval tasks, the decision and the processing notes, newest first; Related lists the approval tasks."),
        ("Submit leave longer than the available balance.", "A warning states the available working days; nothing is saved."),
        ("Submit a valid leave request with a PDF.", "The request is Submitted, the PDF is attached, the Leave register opens, and the directory manager receives an approval in Outlook and Teams."),
        ("Submit an expense claim above the receipt threshold without a receipt.", "A warning requires a receipt; nothing is saved."),
        ("Attach a file with a .exe extension.", "A warning requires PDF, JPG or PNG; the flow also refuses the file if the app check is bypassed."),
        ("Submit a claim above the Finance threshold and approve it as the manager.", "A second approval goes to the Finance approvers; the claim stays Submitted with chip Finance review."),
        ("Cancel an approved leave request that starts in the future.", "Status Cancelled; a Reversal entry is posted and the balance is restored."),
        ("Open Approvals as a manager with pending tasks; select one, enter a comment and select Approve.", "Tiles count waiting, overdue, due today and due soon; the row shows Decision pending at once; within 15 minutes the request is Approved, the requester is emailed, and the record timeline lists the decision."),
        ("Select Reject without a comment, then with a comment.", "Without a comment a warning asks for the reason and nothing is written; with it the request is Rejected and the requester receives the reason."),
        ("Select a colleague under Delegate to and select Delegate; sign in as the colleague.", "The task leaves the original approver's list; the colleague is emailed, sees the task and can decide; delegating to yourself or to the submitter is refused."),
        ("Select three tasks, enter a reason and select Reject selected; select two decided tasks and Approve selected.", "The notification counts recorded, skipped and failed decisions; decided or pending tasks are skipped and never written twice."),
        ("As EELP HR, decide a task assigned to an absent manager.", "The decision is applied and the timeline names the HR decider. A user who is neither approver, delegate, EELP HR nor EELP Administrators sees no decision buttons, and a write by such a user is refused by the flow (scenario QD-05)."),
        ("Turn off the EELP Get User Context flow and open EELP as a member of EELP HR.", "Home states that the group membership could not be confirmed; Onboarding, Operations overview and Administration are not listed. Turn the flow on and select Refresh: the screens appear."),
        ("Turn off the EELP Request Action flow and submit a valid leave request.", "A warning says the request was saved as a draft but not submitted; the form keeps every entry. The Leave register lists the draft with Submit draft; after the flow is turned on, Submit draft sends it for approval."),
        ("Pre-register a visitor for another host, then select Cancel visit.", "Status Cancelled. A user who did not register the visit sees no Cancel visit button, and EELP Request Action refuses the change."),
        ("As reception, check in a visitor without a badge number, then with one; select two checked-in visitors and Check out selected.", "A warning asks for the badge number; with it the visitor is Checked In; the bulk action checks both out and reports skipped rows."),
        ("As a hiring manager, submit a new hire request; after approval open the journey.", "The pipeline counts the hire under Preboarding; the journey shows milestones from preboarding to day 90 and the checklist by owner; the manager can update Manager tasks."),
        ("As EELP HR, select three open tasks and Mark selected complete.", "The three tasks show Completed; the notification states the count; a failure is counted and reported."),
        ("Submit a document whose type and department have no matrix rule.", "A warning asks Human Resources to add a rule; nothing is saved."),
        ("Approve a Policy document, then open Documents, view Policies to acknowledge, as EELP HR and select Acknowledge.", "The row shows Acknowledged; a second Acknowledge says it is already recorded; the record detail timeline lists the acknowledgement."),
        ("Select New version on an approved document.", "The form opens with title, type and department filled and the next version number; the approver is shown from the matrix."),
        ("Record an asset return as an administrator in the Assignments view.", "The assignment is Returned; within minutes the asset is Available; the asset record timeline shows the return."),
        ("Open Administration as an administrator.", "Data source, release, last load with duration, theme, roles and the row count of every collection are shown; a collection at 2000 rows shows Limit reached."),
    ]
    if appctx.MODE == "ALL":
        tests.append(("Switch `varDataSource` to `\"Dataverse\"` after migration and repeat tests 1 to %d." % len(tests), "Identical behaviour."))
    for i_, (a, b) in enumerate(tests, 1):
        w("| %d | %s | %s |" % (i_, a, b))
    w()
    w("## 11. Notification catalogue")
    w()
    w("All messages use `Notify`: success with `NotificationType.Success`, validation with `NotificationType.Warning`, failures with `NotificationType.Error` and the instruction to retry or contact the EELP Administrators group. "
      "Every write and every load is wrapped in `IfError`; bulk actions count and report failed rows.")
    w()
    w("## 12. Studio build order")
    w()
    w("Build or update the app in Power Apps Studio in this order. `docs/studio-build-checklist.md` gives the same order with the live app and environment identifiers and a check per step.")
    w()
    for i_, step in enumerate(studio_steps(), 1):
        w("%d. %s" % (i_, step))
    w()
    w("## 13. Known limits")
    w()
    w("- Delegation: every collection loads at most the data row limit (2000 rows) per source with the filters in section 5; Administration shows when a collection reaches the limit.")
    w("- Working days exclude weekends but not public holidays.")
    w("- Decisions are applied by the approval flows at their next poll of the Approval Queue, every 15 minutes, so a decision takes up to 15 minutes to reach the request. Each waiting decision costs about 96 flow actions per day; with the Microsoft 365 per-user limit of 6,000 Power Platform requests per day, plan for at most about 50 decisions waiting at the same time per flow owner account, or give the flow owner a Power Automate Premium licence. Microsoft Approvals (Outlook and Teams actionable messages) is no longer used.")
    w("- The flows trust the Editor of the queue item. If a flow changes the item between the user's write and the next poll (only the reminder of EELP Operations Maintenance could, and it skips items with a requested decision), the request is refused with a notification and the user decides again.")
    w("- Contribute on the own task item lets an approver change other columns of that item outside the app; the flows read only the three decision columns and keep the approver of record in the audit note.")
    w("- Acknowledgement covers the documents a user can read: own submissions, and every document for EELP HR and EELP Administrators. Approved policies reach every employee only after the site owner widens read access to approved policy files; that is a security decision outside this release.")
    w("- The audit timeline is assembled from the record's dates, decision fields, the Approval Queue tasks the user may read and the processing notes of the flows. The complete change history is the version history of the item.")
    w("- A hiring manager sees the onboarding tasks assigned to them; tasks of other teams are visible to EELP HR and EELP Administrators.")
    w("- Requesters create items but cannot edit them. Leave requests, expense claims and new hire requests are saved as Draft and submitted through the `EELPRequestAction` flow; documents are submitted through `EELPSubmitDocument`; "
      "a visitor registration is created as Submitted because Visitor Status has no Draft value. Every cancellation goes through `EELPRequestAction`, which checks ownership and the allowed status change. "
      "Every flow call and its success and failure path is listed in `docs/app-flow-wiring.md`.")
    w("- A Document Approvals draft left by a refused or failed submission has no submit or cancel action in the app; the user submits the corrected document again, which creates a new item.")
    w("- The modern Attachments control limits the number of files (`MaxAttachments`). Its size-limit and file-type property names were not confirmed; the app checks the file extension and the `EELP Attach File` flow enforces type and size on the server.")
    w("- Formulas have been checked by `tests/validate.py` for names, brackets and structure and by `tests/app_scenarios.py` for roles, navigation and drill-down; they have not been executed in Power Apps Studio. The live app is updated in Studio by following section 12.")
    w("")
    return "\n".join(out)


def studio_steps():
    """Studio build order: shared by section 12 of the specification and docs/studio-build-checklist.md."""
    return [
        "Apply the 1.3 site template with `scripts/Deploy-EELP.ps1` (dry run first; it creates the Document Acknowledgements list and the Approval Queue columns Requested Decision and Delegate Email), then run `scripts/Set-EELPSecurity.ps1` (EELP HR becomes EELP Records Manager on Approval Queue; own-item security on Document Acknowledgements). `scripts/Update-EELPRelease.ps1` is needed only on a site that still runs release 1.0.",
        "Flows: wait until no approval is open (or accept that open runs finish on Microsoft Approvals), then " + ("import the flow solution in `dist/` (Solutions, Import solution; steps and risks in `dist/README.md`) or " if appctx.MODE != "DV" else "") + "turn off and re-import EELP Leave Approval, EELP Expense Approval, EELP Onboarding Approval, EELP Document Approval, EELP Visitor Host Approval and EELP Operations Maintenance from `flow/` (`docs/flow-deployment-guide.md`), then turn them on. The EELP Approvals connection reference is no longer needed.",
        "Open the app in Power Apps Studio, save a copy as a backup version (File, Save as), and confirm the settings in section 2 (modern controls on, data row limit 2000).",
        "Data: add the Document Acknowledgements source (section 3), refresh every existing data source, and confirm that Office 365 Users and the four flows (EELP Get User Context, EELP Request Action, EELP Attach File, EELP Submit Document) are connected.",
        "Media: import all %d SVG files from `app/media/` (day and night drawings). Skip this step when you use the paste-ready variant `app/src/paste/`, which has no icons." % (2 * len(ICONS)),
        "App.OnStart: replace the formula with section 6 and run OnStart. Confirm in Variables that `varThemeLight`, `varThemeDark`, `colNavItems`, `colViews` and `colPersonas` are filled. Skip this step with the paste-ready variant: its `scrHome.OnVisible` runs the start-up once.",
        "Remove the release 1.2 screen `scrMyRequests` after the new screens work: its content moves to `scrLeave`, `scrExpenses` and `scrMyWork`. Keep `scrHome`, `scrDashboard`, `scrNewLeave`, `scrExpense` and `scrManagerApprovals` and rebuild their controls from section 9.",
        "Build the shell once on `scrHome` (`conRoot_Hm` with header, command bar, left navigation, content and bottom navigation), test day and night mode, then copy it to every other screen and rename the suffix.",
        "Create the screens in section 9 order: %s. For each screen paste its control tree from `app/src/paste/<screen>.pa.yaml` (paste-ready: no media, no theme variables, no App.OnStart; steps in `app/src/paste/README.md`) or, after steps 4 and 5, from `app/src/<screen>.pa.yaml` (full design with icons and night mode); or create the controls in the table order (parents first) and paste the properties." % ", ".join("`%s`" % sc["name"] for sc in SCREENS),
        "Build one grid completely (`scrLeave`, `conGrid_Le`) and test search, chips, sort, bulk bar, detail panel, and the empty, loading and error states; then copy it to the other list screens and adapt the formulas from section 9.",
        "Paste the OnVisible formula of every screen (included in each `.pa.yaml` file) and check the OnSelect formulas of the Home tiles and the Operations overview figures (sections 8.2 and 8.3).",
        "Approvals: as an approver, approve, reject with a reason, delegate and bulk-decide test tasks; confirm within 15 minutes that each request changes status and that the timeline shows the decision (section 10).",
        "Set `App.StartScreen` to `scrHome`. Run App checker and resolve every formula error and accessibility warning.",
        "Test with the five personas (Employee, Manager, EELP HR, EELP Finance, EELP Administrators) using section 10 and `docs/visual-qa-checklist.md`, at phone, tablet and desktop width, in day and night mode.",
        "Publish. Sharing does not change: the new list inherits the site groups.",
    ]


# ------------------------------------------------------------------ flow calls (source of docs/app-flow-wiring.md)
APP_FLOWS = {"EELPGetUserContext": "EELP Get User Context", "EELPRequestAction": "EELP Request Action",
             "EELPAttachFile": "EELP Attach File", "EELPSubmitDocument": "EELP Submit Document"}
RUN_RE = re.compile(r"\b(EELP[A-Za-z]+)\.Run\(")


def split_args(text, start):
    """Arguments of the call whose opening bracket is at text[start - 1]; returns (args, end index)."""
    depth, i, cur, args, inq = 0, start, "", [], False
    while i < len(text):
        ch = text[i]
        if inq:
            cur += ch
            if ch == '"':
                inq = False
        elif ch == '"':
            inq, cur = True, cur + ch
        elif ch in "({[":
            depth += 1
            cur += ch
        elif ch in ")}]":
            if depth == 0:
                if cur.strip():
                    args.append(cur.strip())
                return args, i
            depth -= 1
            cur += ch
        elif ch == "," and depth == 0:
            args.append(cur.strip())
            cur = ""
        else:
            cur += ch
        i += 1
    raise ValueError("unbalanced call in %s" % text[:80])


def calls_in(formula):
    """(flow, args, result variable, success status) for every flow call in one formula."""
    out = []
    for m in RUN_RE.finditer(formula):
        args, _ = split_args(formula, m.end())
        before = formula[:m.start()]
        v = re.search(r"Set\((var\w+), IfError\($", before)
        var = v.group(1) if v else None
        ok = re.search(r"%s\.status (?:=|<>) \"(\w+)\"" % var, formula[m.end():]) if var else None
        out.append((m.group(1), args, var, ok.group(1) if ok else None))
    return out


def flow_calls():
    """Every flow call of the app: App.OnStart, screen OnVisible and control properties, after the formulas are resolved."""
    build_screens()
    rows = [dict(screen="App", title="App", control="App", prop="OnStart", triggers=[], flow=f, args=a, var=v, ok=o) for f, a, v, o in calls_in(onstart())]
    for sc in SCREENS:
        props = {c.name: [(p, resolve(f)) for p, f in c.props] for c in sc["controls"]}
        for f, a, v, o in calls_in(sc["onvisible"]):
            rows.append(dict(screen=sc["name"], title=sc["title"], control=sc["name"], prop="OnVisible", triggers=[], flow=f, args=a, var=v, ok=o))
        for c in sc["controls"]:
            for pn, pf in props[c.name]:
                for f, a, v, o in calls_in(pf):
                    triggers = [x.name for s2 in SCREENS for x in s2["controls"] if dict(x.props).get("OnSelect") == "Select(%s)" % c.name]
                    triggers += [y.name for s2 in SCREENS for y in s2["controls"] if any(dict(y.props).get("OnSelect") == "Select(%s)" % t for t in triggers) and y.name not in triggers]
                    rows.append(dict(screen=sc["name"], title=sc["title"], control=c.name, prop=pn, triggers=triggers, flow=f, args=a, var=v, ok=o,
                                     visible=dict(c.props).get("Visible", "true")))
    return rows


def build_all(out):
    os.makedirs(os.path.join(out, "app"), exist_ok=True)
    write_tokens(out)
    for mode, fn in (("ALL", "app-spec.md"), ("SP", "app-spec-sharepoint.md"), ("DV", "app-spec-dataverse.md")):
        appctx.MODE = mode
        text = generate()
        with open(os.path.join(out, "app", fn), "w", encoding="utf-8") as fh:
            fh.write(text)
    appctx.MODE = "ALL"

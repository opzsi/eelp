"""Control model of the app specification: Ctl, the screen registry, navigation, the application shell
(header, breadcrumb, command bar, left navigation, right detail panel), operable grids and reusable control groups."""
import app_context as appctx
from app_data import *


# ------------------------------------------------------------------ control model
class Ctl:
    def __init__(self, name, typ, parent, preset="", layout="", icon="", props=None, aria=None):
        self.name, self.type, self.parent, self.preset, self.layout, self.icon, self.props, self.aria = name, typ, parent, preset, layout, icon, props or [], aria


SCREENS = []
NAV = [  # key, label, icon, screen, visibility, primary on phone, section
    ("Home", "Home", "Home", "scrHome", "true", True, "Workspace"),
    ("MyWork", "My work", "TaskList", "scrMyWork", "true", True, "Workspace"),
    ("Approvals", "Approvals", "CheckmarkCircle", "scrManagerApprovals", "true", True, "Workspace"),
    ("Leave", "Leave", "CalendarAdd", "scrLeave", "true", True, "Requests"),
    ("Expenses", "Expenses", "Money", "scrExpenses", "true", True, "Requests"),
    ("Onboarding", "Onboarding", "PersonAdd", "scrOnboarding", "varIsManager || varIsHr || varIsAdministrator", False, "Operations"),
    ("Assets", "Assets", "Laptop", "scrAssets", "true", False, "Operations"),
    ("Visitors", "Visitors", "People", "scrVisitors", "true", False, "Operations"),
    ("Documents", "Documents", "Document", "scrDocuments", "true", False, "Operations"),
    ("Operations", "Operations overview", "Board", "scrDashboard", "varCanViewOperations", False, "Insights and administration"),
    ("Administration", "Administration", "Settings", "scrAdminDiagnostics", "varIsAdministrator", False, "Insights and administration"),
]
NAV_SCREEN = {k: s for k, _, _, s, _, _, _ in NAV}
NAV_LABEL = {k: l for k, l, _, _, _, _, _ in NAV}


def nav_formula(g):
    return "Switch(%s.Selected.Key,\n%s\n)" % (g, ",\n".join('  "%s", Navigate(%s, ScreenTransition.None)' % (k, s) for k, _, _, s, _, _, _ in NAV))


def screen(code_, name, title, suffix, icon, purpose, onvisible, mobile, tablet, desktop, controls, nav_key=None, kind="list"):
    SCREENS.append(dict(code=code_, name=name, title=title, s=suffix, icon=icon, purpose=purpose, onvisible=onvisible, bp=(mobile, tablet, desktop),
                        controls=controls, nav=nav_key, kind=kind))


def img(name, parent, icon, preset="Icon.Action", layout="20 x 20", extra=None):
    return Ctl(name, "Image", parent, preset, layout, icon, [("Image", M(icon))] + (extra or []))


def action(key, s, icon, text, onselect, parent, preset="Button.Primary", extra=None, vis=None, aria=None):
    props = [("Text", '"%s"' % text), ("OnSelect", onselect)] + (extra or [])
    if vis:
        props.append(("Visible", vis))
    return [Ctl("ico%s_%s" % (key, s), "Image", parent, "Icon.Action", "20 x 20, OnSelect selects the button", icon,
                [("Image", M(icon)), ("OnSelect", "Select(btn%s_%s)" % (key, s))] + ([("Visible", vis)] if vis else [])),
            Ctl("btn%s_%s" % (key, s), "Button", parent, preset, "Height per preset", "", props, aria=aria or text)]


def shell(s, title, icon, nav_key, crumbs, commands, body, panel=None):
    """Application shell of every screen.
    Header: screen icon, app name, screen title, day/night switch, signed-in user.
    Command bar: breadcrumb (Home / section / page), the screen commands, Refresh.
    Shell: left navigation (all permitted modules in sections), scrolling content, optional right detail panel.
    Phone: bottom navigation with the five primary items."""
    c = [Ctl("conRoot_" + s, "Vertical container", "Screen", "Root", "X 0, Y 0, Width Parent.Width, Height Parent.Height, no absolute children"),
         Ctl("conHeader_" + s, "Horizontal container", "conRoot_" + s, "Header", "Height 56, fills width"),
         img("icoHeader_" + s, "conHeader_" + s, icon, "Icon.Header", "24 x 24"),
         Ctl("lblApp_" + s, "Label", "conHeader_" + s, "Label.Heading", "Auto width", "", [("Text", '"%s"' % APP_NAME), ("Color", "varTheme.Accent")]),
         Ctl("lblTitle_" + s, "Label", "conHeader_" + s, "Label.Title", "FillPortions 1", "", [("Text", '"%s"' % title)])]
    c += action("Theme", s, "WeatherMoon", "Night mode", "Set(varDark, !varDark);\nSet(varTheme, If(varDark, varThemeDark, varThemeLight))", "conHeader_" + s, "Button.Command",
                extra=[("Text", 'If(varDark, "Day mode", "Night mode")')], aria="Switch between day mode and night mode")
    c[-2].props[0] = ("Image", "If(varDark, %s, %s)" % (dark(ICONS["WeatherSunny"][0]), ICONS["WeatherMoon"][0]))
    c[-1].props = [p for p in c[-1].props if not (p[0] == "Text" and p[1] == '"Night mode"')]
    c += [Ctl("lblUser_" + s, "Label", "conHeader_" + s, "Label.Caption", "Hidden on phone", "", [("Text", 'varUserName & " | " & varPersona'), ("Visible", "App.Width >= varBreakpointPhone")]),
          Ctl("conCommand_" + s, "Horizontal container", "conRoot_" + s, "CommandBar", "Height 48 (56 phone), horizontal scroll on phone")]
    c += action("CrumbHome", s, "Home", "Home", "Navigate(scrHome, ScreenTransition.None)", "conCommand_" + s, "Button.Subtle", aria="Breadcrumb: Home")
    c += [Ctl("lblCrumb_" + s, "Label", "conCommand_" + s, "Label.Caption", "Breadcrumb trail; FillPortions 1", "", [("Text", '"%s"' % "".join(" / " + x for x in crumbs))])]
    c += commands
    c += action("Refresh", s, "ArrowSync", "Refresh", "@RELOAD", "conCommand_" + s, "Button.Command", aria="Refresh data")
    c += [Ctl("conShell_" + s, "Horizontal container", "conRoot_" + s, "Shell", "FillPortions 1"),
          Ctl("galSideNav_" + s, "Gallery (vertical)", "conShell_" + s, "Nav.Side", "Width 248 desktop, 64 tablet, hidden phone", "",
              [("Items", "colNavItems"), ("Visible", "App.Width >= varBreakpointPhone"), ("Width", "If(App.Width >= varBreakpointTablet, 248, 64)"),
               ("TemplateSize", "If(App.Width >= varBreakpointTablet, 64, 48)"),
               ("TemplateFill", 'If(ThisItem.Key = varActiveScreen, varTheme.Selected, RGBA(0, 0, 0, 0))'), ("OnSelect", nav_formula("galSideNav_" + s))], aria="Primary navigation"),
          Ctl("lblNavSection_" + s, "Label", "galSideNav_" + s, "Label.Caption", "Section caption above the first item of a section; desktop only", "",
              [("Text", "Upper(ThisItem.Section)"), ("Visible", "ThisItem.SectionStart && App.Width >= varBreakpointTablet")]),
          Ctl("icoNavItem_" + s, "Image", "galSideNav_" + s, "Icon.Nav", "24 x 24, template child", "navigation items", [("Image", "If(varDark, ThisItem.IconDark, ThisItem.Icon)")]),
          Ctl("lblNavItem_" + s, "Label", "galSideNav_" + s, "Label.Body", "Visible on desktop only", "",
              [("Text", "ThisItem.Label"), ("Visible", "App.Width >= varBreakpointTablet"), ("Color", "If(ThisItem.Key = varActiveScreen, varTheme.Accent, varTheme.Text)"),
               ("FontWeight", "If(ThisItem.Key = varActiveScreen, FontWeight.Semibold, FontWeight.Normal)")]),
          Ctl("conContent_" + s, "Vertical container", "conShell_" + s, "Content", "FillPortions 1, vertical scroll")]
    c += body
    if panel:
        c += panel
    c += [Ctl("galBottomNav_" + s, "Gallery (horizontal)", "conRoot_" + s, "Nav.Bottom", "Height 56, phone only", "",
              [("Items", "Filter(colNavItems, Primary)"), ("Visible", "App.Width < varBreakpointPhone"), ("TemplateSize", "Parent.Width / CountRows(Filter(colNavItems, Primary))"),
               ("OnSelect", nav_formula("galBottomNav_" + s))], aria="Primary navigation"),
          Ctl("icoBottomItem_" + s, "Image", "galBottomNav_" + s, "Icon.Nav", "24 x 24, centred, template child", "navigation items", [("Image", "If(varDark, ThisItem.IconDark, ThisItem.Icon)")]),
          Ctl("lblBottomItem_" + s, "Label", "galBottomNav_" + s, "Label.Caption", "Below the icon, centred", "",
              [("Text", "ThisItem.Label"), ("Color", "If(ThisItem.Key = varActiveScreen, varTheme.Accent, varTheme.Subtle)"), ("Align", "Align.Center")])]
    return c


def card(name, parent, width=None, extra="", vis=None):
    props = ([("Width", width)] if width else []) + ([("Visible", vis)] if vis else [])
    return Ctl(name, "Vertical container", parent, "Card", extra, "", props)


def field(key, s, caption, ctl, parent, width=COLS2):
    text = caption[1:] if caption.startswith("=") else '"%s"' % caption  # "=" marks a formula caption
    if ctl.aria is None:
        ctl.aria = (caption if not caption.startswith("=") else ctl.name).split(":")[0].split(" (")[0]
    return [Ctl("conFld%s_%s" % (key, s), "Vertical container", parent, "Field", "", "", [("Width", width)]),
            Ctl("lblCap%s_%s" % (key, s), "Label", "conFld%s_%s" % (key, s), "Label.Caption", "", "", [("Text", text)]),
            ctl]


def readonly(key, s, caption, text, parent, width=COLS2):
    return field(key, s, caption, Ctl("lbl%sValue_%s" % (key, s), "Label", "conFld%s_%s" % (key, s), "Label.ReadOnly", "Read-only value", "", [("Text", text)]), parent, width)


def heading(name, parent, text, icon=""):
    return Ctl(name, "Label", parent, "Label.Heading", "", icon, [("Text", text)])


def err_label(name, parent, var):
    return Ctl(name, "Label", parent, "Label.Error", "Full width", "Warning", [("Text", var), ("Visible", "!IsBlank(%s)" % var)])


def empty_label(name, parent, text, cond):
    return Ctl(name, "Label", parent, "Label.Caption", "", "", [("Text", '"%s"' % text), ("Visible", cond)])


# ------------------------------------------------------------------ status pills (colour plus text, never colour alone)
PILL_SUCCESS = ["Approved", "Completed", "Paid", "Expected", "Available", "Returned", "Checked Out", "Posted", "Valid", "On track", "Acknowledged", "Active"]
PILL_DANGER = ["Rejected", "Error", "Lost", "Expired", "Overdue", "Blocked", "Retired"]
PILL_WARNING = ["Submitted", "In Review", "In Progress", "Checked In", "Due today", "Due soon", "Expiring", "Maintenance", "Escalated", "Finance Review", "To acknowledge", "Decision pending"]


def _sw(expr, groups, default):
    parts = []
    for values, tok in groups:
        for v in values:
            parts += ['"%s"' % v, tok]
    return "Switch(%s, %s, %s)" % (expr, ", ".join(parts), default)


def pill_fg(expr):
    return _sw(expr, [(PILL_SUCCESS, "varTheme.Success"), (PILL_DANGER, "varTheme.Danger"), (PILL_WARNING, "varTheme.Warning")], "varTheme.Text")


def pill_bg(expr):
    return _sw(expr, [(PILL_SUCCESS, "varTheme.SuccessBg"), (PILL_DANGER, "varTheme.DangerBg"), (PILL_WARNING, "varTheme.WarningBg")], "varTheme.NeutralBg")


def pill(name, parent, expr, layout="Auto width, height 24"):
    return Ctl(name, "Label", parent, "Label.Pill", layout, "", [("Text", expr), ("Color", pill_fg(expr)), ("Fill", pill_bg(expr))])


STATUS_COLOR = pill_fg("ThisItem.Status")


# ------------------------------------------------------------------ drill-down (KPI tiles to filtered lists)
def drill(target, view, chip="All", search='""'):
    """Opens list screen `target` (screen suffix) with a view and a filter chip preselected."""
    scr = {sc_: n for n, sc_ in SCREEN_SUFFIX.items()}[target]
    return 'Set(varDrill, {Screen: "%s", View: "%s", Chip: "%s", Search: %s});\nNavigate(%s, ScreenTransition.None)' % (target, view, chip, search, scr)


SCREEN_SUFFIX = {"scrHome": "Hm", "scrMyWork": "Mw", "scrManagerApprovals": "Ap", "scrDashboard": "Db", "scrLeave": "Le", "scrNewLeave": "Lv", "scrExpenses": "Ec",
                 "scrExpense": "Ex", "scrOnboarding": "Ob", "scrNewHire": "Nh", "scrJourney": "Jn", "scrAssets": "As", "scrAssetForm": "Af", "scrVisitors": "Vs",
                 "scrVisitorForm": "Vf", "scrDocuments": "Dc", "scrDocumentForm": "Df", "scrRecord": "Rd", "scrAdminDiagnostics": "Ad"}


def drill_receiver(s, grids=("",)):
    """OnVisible part of a list screen: initialises the filter chips, then applies a pending drill-down (view, chip, search) once."""
    resets = ["Reset(ddView_%s)" % s] + ["Reset(txtSearch%s_%s)" % (g, s) for g in grids]
    chips = "; ".join("Set(varChip%s_%s, varDrill.Chip)" % (g, s) for g in grids)
    init = "; ".join('If(IsBlank(varChip%s_%s), Set(varChip%s_%s, "All"))' % (g, s, g, s) for g in grids)
    return lines(init + ";", 'If(', '  !IsBlank(varDrill) && varDrill.Screen = "%s",' % s,
                 '  Set(varView_%s, varDrill.View); %s; Set(varSearch_%s, varDrill.Search); Set(varDrill, Blank()); %s' % (s, chips, s, "; ".join(resets)), ')')


# ------------------------------------------------------------------ views (saved views per list screen, role gated)
VIEWS = {}  # suffix -> [(label, gate)]


def view_bar(s, views, default):
    """default: a quoted view label or a formula that returns one."""
    """Screen-level view selector: the saved views of the screen that the user's roles permit (colViews)."""
    VIEWS[s] = views
    return [Ctl("conViewBar_" + s, "Horizontal container", "conContent_" + s, "Toolbar", "Full width, wraps"),
            img("icoView_" + s, "conViewBar_" + s, "Filter"),
            Ctl("ddView_" + s, "Dropdown", "conViewBar_" + s, "Input.Compact", "Width 240", "",
                [("Items", 'Filter(colViews, Screen = "%s")' % s), ("Value", "Label"), ("Default", "Coalesce(varView_%s, %s)" % (s, default)),
                 ("OnChange", "Set(varView_%s, Self.Selected.Label); Set(varPanelOpen, false)" % s)], aria="Saved view")]


def view_is(s, label):
    return 'ddView_%s.Selected.Label = "%s"' % (s, label)


# ------------------------------------------------------------------ operable grid
GRIDS = {}  # (suffix, key) -> dict(chips=[...], sorts=[...], columns=[...], source=...)


def grid(s, key, parent, title, source, columns, chips, sorts, search, status_expr, row_actions=None, bulk=None, empty=("No records match.", "Clear the search or choose another filter chip."),
         vis=None, open_formula=None, row_height="If(App.Width < varBreakpointPhone, 112, 64)", panel=True, select=("ThisItem.Ref", '""'), search_words=("reference", "name", "status"), bulk_extra=None, select_only=False):
    """Dense operable grid: search, filter chips with counts, sort, column header, status pill, row selection for bulk
    actions, row actions, open record, and empty, loading and error states.
    columns: [(header, expr, width)] ; chips: [(label, condition)] ; sorts: [(label, column, ascending)]"""
    k, g = key, "galGrid%s_%s" % (key, s)
    GRIDS[(s, key)] = dict(title=title, chips=[c for c, _ in chips], sorts=[x for x, _, _ in sorts], columns=[h for h, _, _ in columns], source=source, gallery=g, bulk=bool(bulk))
    chip_var = "varChip%s_%s" % (k, s)
    chip_sw = "Switch(%s, %s, true)" % (chip_var, ", ".join('"%s", %s' % (c, cond) for c, cond in chips if c != "All"))
    chip_count = "Switch(ThisItem.Value, %s, true)" % ", ".join('"%s", %s' % (c, cond) for c, cond in chips if c != "All")
    srch = "txtSearch%s_%s" % (k, s)
    search_cond = "(IsBlank(%s.Text) || %s)" % (srch, " || ".join("%s.Text in row.%s" % (srch, f) for f in search))
    sort_sw = "Switch(%s.Selected.Value, %s, rows)" % ("ddSort%s_%s" % (k, s), ", ".join('"%s", SortByColumns(rows, "%s", SortOrder.%s)' % (lab, col, "Ascending" if asc else "Descending") for lab, col, asc in sorts))
    items = "With({rows: Filter(%s As row, %s, %s)}, %s)" % (source, chip_sw, search_cond, sort_sw)
    box = "conGrid%s_%s" % (k, s)
    c = [card(box, parent, None, "Full width", vis),
         heading("lblGridTitle%s_%s" % (k, s), box, '"%s"' % title),
         Ctl("conToolbar%s_%s" % (k, s), "Horizontal container", box, "Toolbar", "Search, sort and clear filters; wraps on phone"),
         img("icoSearch%s_%s" % (k, s), "conToolbar%s_%s" % (k, s), "Search"),
         Ctl(srch, "Text input", "conToolbar%s_%s" % (k, s), "Input.Search", "Width 320, full width on phone", "",
             [("HintText", '"Search by %s"' % ", ".join(search_words)), ("Default", "varSearch_%s" % s),
              ("OnChange", "Set(varPanelOpen, false)")], aria="Search " + title.lower()),
         img("icoSort%s_%s" % (k, s), "conToolbar%s_%s" % (k, s), "ArrowSort"),
         Ctl("ddSort%s_%s" % (k, s), "Dropdown", "conToolbar%s_%s" % (k, s), "Input.Compact", "Width 200", "",
             [("Items", "[%s]" % ", ".join('"%s"' % x for x, _, _ in sorts)), ("Default", '"%s"' % sorts[0][0])], aria="Sort order")]
    c += action("ClearFilters%s" % k, s, "ArrowReset", "Clear filters", 'Set(%s, "All"); Reset(%s); Reset(ddSort%s_%s)' % (chip_var, srch, k, s), "conToolbar%s_%s" % (k, s), "Button.Subtle", aria="Clear search and filters")
    c += [Ctl("galChips%s_%s" % (k, s), "Gallery (horizontal)", box, "Gallery.Chips", "Height 40, scrolls horizontally", "",
              [("Items", "[%s]" % ", ".join('"%s"' % x for x, _ in chips))], aria="Filter chips"),
          Ctl("btnChip%s_%s" % (k, s), "Button", "galChips%s_%s" % (k, s), "Button.Chip", "Template child, auto width", "",
              [("Text", 'ThisItem.Value & " (" & CountRows(Filter(%s As row, %s)) & ")"' % (source, chip_count)), ("OnSelect", "Set(%s, ThisItem.Value); Set(varPanelOpen, false)" % chip_var),
               ("Fill", "If(ThisItem.Value = %s, varTheme.AccentFill, varTheme.Surface)" % chip_var), ("Color", "If(ThisItem.Value = %s, varTheme.OnAccent, varTheme.Text)" % chip_var)],
              aria="Filter chip"),
          Ctl("lblCount%s_%s" % (k, s), "Label", box, "Label.Caption", "Full width", "",
              [("Text", '"Showing " & CountRows(%s.AllItems) & " of " & CountRows(%s) & " records" & If(%s = "All", "", ", filter " & %s)' % (g, source, chip_var, chip_var))])]
    if bulk:
        c += [Ctl("conBulk%s_%s" % (k, s), "Horizontal container", box, "Toolbar", "Visible while rows are selected", "", [("Visible", 'CountRows(Filter(colSelected, Screen = "%s%s")) > 0' % (s, k))]),
              Ctl("lblSelected%s_%s" % (k, s), "Label", "conBulk%s_%s" % (k, s), "Label.Strong", "", "", [("Text", 'CountRows(Filter(colSelected, Screen = "%s%s")) & " selected"' % (s, k))])]
        c += bulk_extra or []
        for bk, bicon, btext, bformula, bvis in bulk:
            c += action(bk, s, bicon, btext, bformula, "conBulk%s_%s" % (k, s), "Button.Secondary", vis=bvis)
        c += action("ClearSelection%s" % k, s, "DismissCircle", "Clear selection", 'RemoveIf(colSelected, Screen = "%s%s")' % (s, k), "conBulk%s_%s" % (k, s), "Button.Subtle")
    c += [Ctl("conHead%s_%s" % (k, s), "Horizontal container", box, "Row", "Column header; tablet and desktop only", "", [("Visible", "App.Width >= varBreakpointPhone"), ("Fill", "varTheme.SurfaceAlt")])]
    for i, (h, _, w) in enumerate(columns):
        c.append(Ctl("lblHead%s%d_%s" % (k, i + 1, s), "Label", "conHead%s_%s" % (k, s), "Label.GridHeader", "Width %s" % w, "", [("Text", '"%s"' % h), ("Width", w)]))
    gal_props = [("Items", items), ("TemplateSize", row_height), ("Visible", "!varLoading")]
    if select_only:
        gal_props.append(("OnSelect", "Set(varPanelOpen, true)"))
    elif open_formula and panel:
        gal_props.append(("OnSelect", "If(App.Width < varBreakpointTablet, %s, Set(varPanelOpen, true))" % indent(open_formula, 2)))
    elif open_formula:
        gal_props.append(("OnSelect", open_formula))
    c.append(Ctl(g, "Gallery (vertical)", box, "Gallery.Grid", "Height 520 (560 phone); rows 64 high (112 phone, fields stack)", "", gal_props, aria=title))
    if bulk:
        c.append(Ctl("chkSelect%s_%s" % (k, s), "Check box", g, "Input.RowCheck", "Template child, first column, 44 x 44", "",
                     [("Default", '!IsBlank(LookUp(colSelected, Screen = "%s%s" && ItemId = ThisItem.ItemId))' % (s, k)),
                      ("OnCheck", 'Collect(colSelected, {Screen: "%s%s", ItemId: ThisItem.ItemId, Ref: %s, Email: %s})' % (s, k, select[0], select[1])),
                      ("OnUncheck", 'RemoveIf(colSelected, Screen = "%s%s" && ItemId = ThisItem.ItemId)' % (s, k))], aria="Select row"))
    for i, (h, expr, w) in enumerate(columns):
        c.append(Ctl("lblCol%s%d_%s" % (k, i + 1, s), "Label", g, "Label.Strong" if i == 0 else "Label.Body", "Template child, width %s; stacks on phone" % w, "", [("Text", expr)]))
    c.append(pill("lblPill%s_%s" % (k, s), g, status_expr))
    if open_formula:
        c += action("Open%s" % k, s, "Open", "Open", open_formula, g, "Button.Subtle", aria="Open record")
    c += row_actions or []
    c += [Ctl("lblLoading%s_%s" % (k, s), "Label", box, "Label.Caption", "Loading state", "", [("Text", '"Loading records..."'), ("Visible", "varLoading")]),
          err_label("lblGridError%s_%s" % (k, s), box, "varLoadError"),
          Ctl("conEmpty%s_%s" % (k, s), "Vertical container", box, "Field", "Empty state, centred", "", [("Visible", "!varLoading && CountRows(%s.AllItems) = 0" % g)]),
          img("icoEmpty%s_%s" % (k, s), "conEmpty%s_%s" % (k, s), "Info", "Icon.Empty", "48 x 48"),
          Ctl("lblEmptyTitle%s_%s" % (k, s), "Label", "conEmpty%s_%s" % (k, s), "Label.Strong", "", "", [("Text", '"%s"' % empty[0])]),
          Ctl("lblEmptyHint%s_%s" % (k, s), "Label", "conEmpty%s_%s" % (k, s), "Label.Caption", "", "", [("Text", '"%s"' % empty[1])])]
    return c


def detail_panel(s, gal, title_expr, status_expr, fields, actions):
    """Right detail panel (tablet and desktop): summary of the selected grid row and its next actions."""
    p = "conPanel_" + s
    c = [Ctl(p, "Vertical container", "conShell_" + s, "Panel", "Width %d; tablet and desktop; opens when a row is selected" % PANEL_WIDTH, "",
             [("Visible", "App.Width >= varBreakpointTablet && varPanelOpen && !IsBlank(%s.Selected)" % gal)]),
         Ctl("conPanelHead_" + s, "Horizontal container", p, "Row", ""),
         img("icoPanel_" + s, "conPanelHead_" + s, "PanelRight"),
         Ctl("lblPanelTitle_" + s, "Label", "conPanelHead_" + s, "Label.Heading", "FillPortions 1", "", [("Text", title_expr)]),
         pill("lblPanelStatus_" + s, p, status_expr)]
    for i, (cap, expr) in enumerate(fields, 1):
        c += [Ctl("lblPanelCap%d_%s" % (i, s), "Label", p, "Label.Caption", "", "", [("Text", '"%s"' % cap)]),
              Ctl("lblPanelValue%d_%s" % (i, s), "Label", p, "Label.Body", "", "", [("Text", expr)])]
    c.append(Ctl("conPanelActions_" + s, "Horizontal container", p, "Row", "Wraps"))
    for a in actions:
        c += action(a[0], s, a[1], a[2], a[3], "conPanelActions_" + s, a[4] if len(a) > 4 else "Button.Secondary", vis=a[5] if len(a) > 5 else None)
    c += action("ClosePanel", s, "DismissCircle", "Close panel", "Set(varPanelOpen, false)", "conPanelActions_" + s, "Button.Subtle")
    return c


def tile(s, key, parent, icon, caption, value, onselect, vis=None, width=COLS4):
    """KPI tile with drill-down: value, caption and a View button that opens the filtered list."""
    c = [Ctl("conTile%s_%s" % (key, s), "Vertical container", parent, "Tile", "Width per breakpoint (4, 2, 1 columns)", "", [("Width", width)] + ([("Visible", vis)] if vis else [])),
         img("icoTileCard%s_%s" % (key, s), "conTile%s_%s" % (key, s), icon, "Icon.Card", "24 x 24"),
         Ctl("lblTileValue%s_%s" % (key, s), "Label", "conTile%s_%s" % (key, s), "Label.Metric", "", "", [("Text", "Text(%s)" % value)]),
         Ctl("lblTileCaption%s_%s" % (key, s), "Label", "conTile%s_%s" % (key, s), "Label.Caption", "", "", [("Text", '"%s"' % caption)])]
    c += action("Tile%s" % key, s, "Open", "View", onselect, "conTile%s_%s" % (key, s), "Button.Subtle", aria="View " + caption.lower())
    return c


NO_MANAGER = ('"Your manager is not recorded in the company directory, so this request cannot be routed for approval. '
              'Contact Human Resources at " & varHrMailbox & " to have your manager recorded, then submit again."')
TYPE_OK = 'Lower(Last(Split(First(%s.Attachments).Name, ".")).Value) in ["pdf", "jpg", "jpeg", "png"]'


RESULT_FALLBACK = '{status: "Error", message: FirstError.Message%s}'


def run_flow(var, call, extra=""):
    """Every call of a flow from the app: the flow error becomes a result record, so the caller always tests var.status."""
    return "Set(%s, IfError(%s, %s))" % (var, call, RESULT_FALLBACK % extra)


def request_action(T, idexpr, act):
    """EELP Request Action: the only way a requester changes the status of an own request (Submit or Cancel)."""
    return run_flow("varActionResult", 'EELPRequestAction.Run("%s", %s, "%s")' % (T, idexpr, act))


def attach_and_submit(src_title, att, idvar, after_ok, label, keep_draft):
    """Draft -> attach (EELP Attach File) -> Submitted. When the file is refused the new draft is cancelled through
    EELP Request Action (no draft is left behind) and the form keeps every entry; if that cancellation fails too,
    the draft is kept and listed in the register, where it can be cancelled."""
    return lines(
        "If(",
        "  CountRows(%s.Attachments) > 0," % att,
        "  " + run_flow("varAttachResult", 'EELPAttachFile.Run("%s", %s, {file: {contentBytes: First(%s.Attachments).Value, name: First(%s.Attachments).Name}})' % (src_title, idvar, att, att), ', filename: ""') + ",",
        '  Set(varAttachResult, {status: "Stored", message: "", filename: ""})',
        ");",
        "If(",
        '  varAttachResult.status <> "Stored",',
        "  " + request_action(src_title, idvar, "Cancel") + ";",
        '  If(varActionResult.status <> "Completed", %s);' % keep_draft,
        '  Notify("The file was not accepted, so %s " & varRef & " was not submitted: " & varAttachResult.message & " Your entries are kept: choose a PDF, JPG or PNG file within the limit and submit again." & If(varActionResult.status = "Completed", "", " The unsent draft is listed in the register, where you can cancel it: " & varActionResult.message), NotificationType.Warning),' % label.lower(),
        "  " + indent(after_ok, 2),
        ")")

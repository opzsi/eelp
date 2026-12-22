"""Control model of the app specification: Ctl, the screen registry, navigation and reusable control groups."""
import app_context as appctx
from app_data import *


# ------------------------------------------------------------------ control model
class Ctl:
    def __init__(self, name, typ, parent, preset="", layout="", icon="", props=None):
        self.name, self.type, self.parent, self.preset, self.layout, self.icon, self.props = name, typ, parent, preset, layout, icon, props or []


SCREENS = []
NAV = [  # key, label, icon, screen, visibility, primary on phone
    ("Home", "Home", "Home", "scrHome", "true", True),
    ("NewLeave", "New leave request", "CalendarAdd", "scrNewLeave", "true", True),
    ("Expense", "Expense claim", "Money", "scrExpense", "true", True),
    ("Approvals", "Approvals", "CheckmarkCircle", "scrManagerApprovals", "true", True),
    ("MyRequests", "My requests", "DocumentBulletList", "scrMyRequests", "true", True),
    ("Onboarding", "Onboarding", "PersonAdd", "scrOnboarding", "varIsManager || varIsHr", False),
    ("Assets", "Assets", "Laptop", "scrAssets", "true", False),
    ("Visitors", "Visitors", "People", "scrVisitors", "true", False),
    ("Documents", "Documents", "Document", "scrDocuments", "true", False),
    ("Operations", "Operations overview", "Board", "scrDashboard", "varCanViewOperations", False),
    ("Administration", "Administration", "Settings", "scrAdminDiagnostics", "varIsAdministrator", False),
]


def nav_formula(g):
    return "Switch(%s.Selected.Key,\n%s\n)" % (g, ",\n".join('  "%s", Navigate(%s, ScreenTransition.None)' % (k, s) for k, _, _, s, _, _ in NAV))


def screen(code_, name, title, suffix, icon, purpose, onvisible, mobile, tablet, desktop, controls):
    SCREENS.append(dict(code=code_, name=name, title=title, s=suffix, icon=icon, purpose=purpose, onvisible=onvisible, bp=(mobile, tablet, desktop), controls=controls))


def shell(s, title, icon, body):
    c = [Ctl("conRoot_" + s, "Vertical container", "Screen", "Root", "X 0, Y 0, Width Parent.Width, Height Parent.Height, no absolute children"),
         Ctl("conHeader_" + s, "Horizontal container", "conRoot_" + s, "Header", "Height 56, fills width"),
         Ctl("icoHeader_" + s, "Image", "conHeader_" + s, "Icon.Header", "24 x 24", icon, [("Image", M(icon))]),
         Ctl("lblTitle_" + s, "Label", "conHeader_" + s, "Label.Title", "FillPortions 1", "", [("Text", '"%s"' % title)]),
         Ctl("lblUser_" + s, "Label", "conHeader_" + s, "Label.Caption", "Hidden on phone", "", [("Text", "varUserName"), ("Visible", "App.Width >= varBreakpointPhone")]),
         Ctl("conShell_" + s, "Horizontal container", "conRoot_" + s, "Shell", "FillPortions 1"),
         Ctl("galSideNav_" + s, "Gallery (vertical)", "conShell_" + s, "Nav.Side", "Width 240 desktop, 64 tablet, hidden phone", "",
             [("Items", "colNavItems"), ("Visible", "App.Width >= varBreakpointPhone"), ("Width", "If(App.Width >= varBreakpointTablet, 240, 64)"), ("TemplateSize", "48"),
              ("TemplateFill", 'If(ThisItem.Key = varActiveScreen, ColorFade(varTheme.Accent, 90%), RGBA(0, 0, 0, 0))'), ("OnSelect", nav_formula("galSideNav_" + s))]),
         Ctl("icoNavItem_" + s, "Image", "galSideNav_" + s, "Icon.Nav", "24 x 24, template child", "navigation items", [("Image", "ThisItem.Icon")]),
         Ctl("lblNavItem_" + s, "Label", "galSideNav_" + s, "Label.Body", "Visible on desktop only", "", [("Text", "ThisItem.Label"), ("Visible", "App.Width >= varBreakpointTablet")]),
         Ctl("conContent_" + s, "Vertical container", "conShell_" + s, "Content", "FillPortions 1, vertical scroll")]
    c += body
    c += [Ctl("galBottomNav_" + s, "Gallery (horizontal)", "conRoot_" + s, "Nav.Bottom", "Height 56, phone only", "",
              [("Items", "Filter(colNavItems, Primary)"), ("Visible", "App.Width < varBreakpointPhone"), ("TemplateSize", "Parent.Width / CountRows(Filter(colNavItems, Primary))"),
               ("OnSelect", nav_formula("galBottomNav_" + s))]),
          Ctl("icoBottomItem_" + s, "Image", "galBottomNav_" + s, "Icon.Nav", "24 x 24, centred, template child", "navigation items", [("Image", "ThisItem.Icon")])]
    return c


def card(name, parent, width=None, extra="", vis=None):
    props = ([("Width", width)] if width else []) + ([("Visible", vis)] if vis else [])
    return Ctl(name, "Vertical container", parent, "Card", extra, "", props)


def action(key, s, icon, text, onselect, parent, preset="Button.Primary", extra=None, vis=None):
    props = [("Text", '"%s"' % text), ("OnSelect", onselect)] + (extra or [])
    if vis:
        props.append(("Visible", vis))
    return [Ctl("ico%s_%s" % (key, s), "Image", parent, "Icon.Action", "20 x 20, OnSelect selects the button", icon,
                [("Image", M(icon)), ("OnSelect", "Select(btn%s_%s)" % (key, s))] + ([("Visible", vis)] if vis else [])),
            Ctl("btn%s_%s" % (key, s), "Button", parent, preset, "Height per preset", "", props)]


def field(key, s, caption, ctl, parent, width=COLS2):
    text = caption[1:] if caption.startswith("=") else '"%s"' % caption  # "=" marks a formula caption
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


NO_MANAGER = ('"Your manager is not recorded in the company directory, so this request cannot be routed for approval. '
              'Contact Human Resources at " & varHrMailbox & " to have your manager recorded, then submit again."')
TYPE_OK = 'Lower(Last(Split(First(%s.Attachments).Name, ".")).Value) in ["pdf", "jpg", "jpeg", "png"]'
STATUS_COLOR = ('Switch(ThisItem.Status, "Approved", varTheme.Success, "Completed", varTheme.Success, "Paid", varTheme.Success, "Expected", varTheme.Success, '
                '"Rejected", varTheme.Danger, "Error", varTheme.Danger, "Submitted", varTheme.Warning, varTheme.Subtle)')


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
    the draft is kept and listed under My requests."""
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
        '  Notify("The file was not accepted, so %s " & varRef & " was not submitted: " & varAttachResult.message & " Your entries are kept: choose a PDF, JPG or PNG file within the limit and submit again." & If(varActionResult.status = "Completed", "", " The unsent draft is listed under My requests, where you can cancel it: " & varActionResult.message), NotificationType.Warning),' % label.lower(),
        "  " + indent(after_ok, 2),
        ")")

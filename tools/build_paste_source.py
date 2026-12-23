"""Writes the paste-ready variant of the canvas source: app/src/paste/<screen>.pa.yaml for every screen and app/src/paste/README.md.

It is derived from the SharePoint build (app/src) so that a screen can be pasted into an app that has neither the EELP media
files nor the release 1.3 App.OnStart:
- no media and no icon: Image controls and the day and night switch are removed; navigation shows text labels (short labels on the
  tablet rail and the phone bar);
- no theme variables: every varTheme and varSpacing token is replaced by its day value (ColorValue("#...") or a number), the
  breakpoints by 640 and 1024; there is no night mode in this variant;
- no App.OnStart dependency: scrHome.OnVisible runs the start-up formula once (varEelpReady), every other screen sends the user to
  scrHome until it has run;
- command bar shown from 900 px (App.Width >= 900); below 900 px a wrapping command row with the same commands replaces it, so the
  breadcrumb and the commands never overlap on a phone;
- classic controls only, except the modern Attachments control on the three forms that upload a file (no classic stand-alone
  attachments control exists outside a form).
The generator fails when a media name, a theme variable or a removed control is still referenced."""
import os, re
import app_context as appctx
from app_context import ICONS, LIGHT, SPACING, RADIUS, BP_PHONE, BP_TABLET
from schema import LIVE_APP_ID, LIVE_ENVIRONMENT_ID

COMMAND_BAR_MIN = 900
SHORT = {"Home": "Home", "MyWork": "Work", "Approvals": "Approve", "Leave": "Leave", "Expenses": "Expense", "Onboarding": "Onboard",
         "Assets": "Assets", "Visitors": "Visitors", "Documents": "Docs", "Operations": "Ops", "Administration": "Admin"}
PASTE_TYPES = {  # classic controls (and the containers and galleries every app uses)
    "Vertical container": ("GroupContainer@1.3.0", "AutoLayout"), "Horizontal container": ("GroupContainer@1.3.0", "AutoLayout"),
    "Label": ("Label@2.5.1", None), "Button": ("Classic/Button@2.2.0", None), "Text input": ("Classic/TextInput@2.3.2", None),
    "Text input (multiline)": ("Classic/TextInput@2.3.2", None), "Dropdown": ("Classic/DropDown@2.3.1", None), "Combo box": ("Classic/ComboBox@2.4.0", None),
    "Date picker": ("Classic/DatePicker@2.6.0", None), "Check box": ("Classic/CheckBox@2.1.0", None), "Radio": ("Classic/Radio@2.3.0", None),
    "Gallery (vertical)": ("Gallery@2.15.0", "Vertical"), "Gallery (horizontal)": ("Gallery@2.15.0", "Horizontal"),
    "Attachments (modern)": ("Attachments@2.3.0", None),
}
SPACE = dict(SPACING)
RAD = dict(RADIUS)


NAV_RE = re.compile(r"ClearCollect\(colNavItems, Filter\(Table\(\n.*?\n\s*\), Show\)\)", re.S)


def swap_nav(f, nav_new):
    return NAV_RE.sub(lambda m: nav_new, f)


def inline(f):
    def tok(m):
        n = m.group(1)
        if n in LIGHT:
            return 'ColorValue("%s")' % LIGHT[n]
        if n in RAD:
            return str(RAD[n])
        raise ValueError("unknown theme token varTheme.%s" % n)
    f = re.sub(r"\bvarTheme\.(\w+)", tok, f)
    f = re.sub(r"\bvarSpacing\.(\w+)", lambda m: str(SPACE[m.group(1)]), f)
    f = f.replace('If(varDark, "night", "day")', '"day (paste-ready variant)"')
    return f.replace("varBreakpointPhone", str(BP_PHONE)).replace("varBreakpointTablet", str(BP_TABLET))


def paste_nav_table(nav):
    rows, prev = [], None
    for k, l, ic, _, v, p, sec in nav:
        rows.append('  {Key: "%s", Label: "%s", Short: "%s", Section: "%s", SectionStart: %s, Primary: %s, Show: %s}' % (
            k, l, SHORT[k], sec, "true" if sec != prev else "false", "true" if p else "false", v))
        prev = sec
    return "ClearCollect(colNavItems, Filter(Table(\n%s\n), Show))" % ",\n".join(rows)


THEME_LINE = re.compile(r"^(// 2\. Responsive breakpoints.*|// 3\. Fluent design tokens.*|Set\(varBreakpoint\w+, \d+\);|Set\(varSpacing, .*\);|Set\(varTheme\w*, .*\);|Set\(varDark, false\);)$")


def lean_onstart(onstart, nav_old, nav_new):
    out = [l for l in onstart.split("\n") if not THEME_LINE.match(l)]
    return swap_nav("\n".join(out), nav_new)


def transform(sc, nav_old, nav_new, startup):
    s = sc["s"]
    ctls = []
    for c in sc["controls"]:
        if c.type == "Image" or c.name.startswith("btnTheme_"):
            continue
        props = [(k, inline(swap_nav(v, nav_new))) for k, v in c.props]
        if c.name.startswith(("lblNavItem_", "lblBottomItem_")):
            props = [(k, v) for k, v in props if k not in ("Visible", "Text")]
            props.insert(0, ("Text", "If(App.Width >= %d, ThisItem.Label, ThisItem.Short)" % BP_TABLET if c.name.startswith("lblNavItem_") else "ThisItem.Short"))
        if c.name == "conCommand_" + s:
            props.append(("Visible", "App.Width >= %d" % COMMAND_BAR_MIN))
        ctls.append(type(c)(c.name, c.type, c.parent, c.preset, c.layout, "", props, c.aria))
        if c.name == "conCommand_" + s:
            ctls.append(type(c)("conCommandPhone_" + s, "Horizontal container", "conRoot_" + s, "CommandBar", "Below 900 px; wraps", "",
                                [("Visible", "App.Width < %d" % COMMAND_BAR_MIN), ("LayoutWrap", "true"), ("Height", "If(App.Width < %d, 104, 56)" % BP_PHONE), ("LayoutOverflowX", "LayoutOverflow.Hide")]))
    phone = []
    for c in ctls:
        if c.parent == "conCommand_" + s and c.type == "Button" and not c.name.startswith("btnCrumbHome_"):
            phone.append(type(c)(re.sub(r"^btn(\w+)_", r"btn\1Ph_", c.name), c.type, "conCommandPhone_" + s, c.preset, c.layout, "", list(c.props), c.aria))
    i = [n for n, c in enumerate(ctls) if c.name == "conCommandPhone_" + s][0]
    ctls[i + 1:i + 1] = phone
    ov = inline(swap_nav(sc["onvisible"], nav_new))
    if sc["name"] == "scrHome":
        ov = "If(\n  !varEelpReady,\n  %s;\n  Set(varEelpReady, true)\n);\n%s" % (startup.replace("\n", "\n  "), ov)
    else:
        ov = "If(\n  !varEelpReady,\n  Navigate(scrHome, ScreenTransition.None),\n  %s\n)" % ov.replace("\n", "\n  ")
    return ctls, ov


README = """# EELP paste-ready canvas source

GENERATED by `tools/build.py` (`tools/build_paste_source.py`). Do not edit by hand.

One Power Apps YAML file per screen, for **Paste code** in Power Apps Studio into the live app `{app}` (environment `{env}`),
which has neither the EELP media files nor the release 1.3 App.OnStart. Compared with `app/src/`:

| Topic | Paste-ready variant |
|---|---|
| Media and icons | None. Image controls and the day and night switch are removed; navigation shows text labels ("Approve", "Leave", ...). Importing the 72 SVG files is not needed. |
| Theme | No `varTheme` or `varSpacing`: colours are `ColorValue("#...")` day values, sizes are numbers; breakpoints 640 and 1024 are literal. No night mode. |
| App.OnStart | Not needed. `scrHome.OnVisible` runs the start-up formula once (`varEelpReady`: user, manager, EELP Get User Context, navigation, views, roles, collections). Every other screen sends the user to `scrHome` until it has run. |
| Command bar | Shown from 900 px (`App.Width >= 900`). Below 900 px the same commands appear in a wrapping row (`conCommandPhone_<suffix>`, buttons `btn<Name>Ph_<suffix>`), so nothing overlaps on a phone. |
| Controls | Classic controls only (`Classic/Button`, `Classic/TextInput`, `Classic/DropDown`, `Classic/ComboBox`, `Classic/DatePicker`, `Classic/CheckBox`, `Label`, `GroupContainer`, `Gallery`). Exception: the modern `Attachments` control on `scrNewLeave`, `scrExpense` and `scrDocumentForm`, because Power Apps has no stand-alone classic attachments control. |
| Content | Same screens, grids, filter chips, row check boxes and bulk bars, role-based home sections, approvals decision card with Approve, Reject, Delegate and Approve, Reject and Delegate selected, SLA pills, record detail with the audit timeline and the right detail panel. |

Control version identifiers (`Classic/Button@2.2.0` and so on) are those Studio emitted for these controls when the YAML format was introduced.
They have not been tried in your Studio: this repository has no tenant access.

## Before the first paste (once)

1. Data: add the SharePoint lists named in section 3 of `app/app-spec-sharepoint.md` (including Document Acknowledgements), Office 365 Users,
   and the flows EELP Get User Context, EELP Request Action, EELP Attach File and EELP Submit Document. YAML cannot add connections.
2. App.OnStart can stay as it is; the screens do not use it.

## Paste steps per screen

The clipboard of the machine that runs Studio is needed. If the browser that runs Studio cannot read your clipboard, open the raw file
(`https://raw.githubusercontent.com/opzsi/eelp/main/app/src/paste/<screen>.pa.yaml`) **in the same browser**, select all, copy, and paste in Studio.

1. In Studio, Tree view, select **Screens**, choose **New screen**, **Blank**, and rename it to the name in the table (for a screen that exists in the
   live app, use a temporary name such as `scrHome_13` and rename it after you delete the old screen).
2. Open the file, copy every line **below** `    Children:` (from `      - conRoot_` to the end of the file).
3. In the Tree view select the new screen, open its **...** menu and choose **Paste code** (or press Ctrl+V with the screen selected).
4. Copy the OnVisible formula (the lines under `OnVisible: |-`; leave out the `=` at the start of the first line) into the screen's OnVisible property.
5. Open App checker. Errors that name a control of another screen disappear once that screen is pasted; errors that name a data source or a flow mean step "Before the first paste" is incomplete.

Paste `scrHome` first, then the order below, then set **App.StartScreen** to `scrHome`, save, close and reopen the app (OnVisible of `scrHome` runs the start-up).

| # | Screen | File | Controls |
|---|---|---|---|
{rows}

## When a paste is refused

- **Control or version unknown**: add one control of that type by hand, open **View code** on it, and replace the `Control:` line in the file with the identifier Studio shows.
- **Property unknown**: Studio names it; delete that line from the file and paste again.
- **Large screen times out**: paste the children of `conRoot_<suffix>` one block at a time (`conHeader_`, `conCommand_`, `conCommandPhone_`, `conShell_`, `galBottomNav_`).

## Still manual

Data sources and flows; screen creation and renaming; OnVisible per screen; App.StartScreen; App checker; tests with the five personas
(`app/app-spec-sharepoint.md` section 10); publishing. Nothing in this repository updates the live app.
"""


def build_paste_source(out):
    import build_app_spec as bas
    from app_theme import PRESETS
    from app_formulas import onstart, nav_table
    from app_controls import NAV
    from build_canvas_source import _block, control_props
    appctx.MODE = "SP"
    bas.generate()
    presets = {n: [(k, inline(v)) for k, v in p] for n, p in PRESETS}
    nav_old, nav_new = nav_table(), paste_nav_table(NAV)
    startup = inline(lean_onstart(onstart(), nav_old, nav_new))
    d = os.path.join(out, "app", "src", "paste")
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        if f.endswith(".pa.yaml"):
            os.remove(os.path.join(d, f))
    rows = []
    for sc in bas.SCREENS:
        ctls, ov = transform(sc, nav_old, nav_new, startup)
        names = {c.name for c in ctls}
        kids = {}
        for c in ctls:
            kids.setdefault(c.parent, []).append(c)
        lines = ["# GENERATED by tools/build.py (tools/build_paste_source.py). Paste-ready: no media, no theme variables, no App.OnStart dependency.",
                 "# Screen %s (%s), %d controls. Paste steps: app/src/paste/README.md." % (sc["name"], sc["title"], len(ctls)),
                 "Screens:", "  %s:" % sc["name"], "    Properties:"] + _block("OnVisible", ov, 6) + ["    Children:"]

        def emit(c, ind):
            ctl, variant = PASTE_TYPES[c.type]
            pad = " " * ind
            out_ = ["%s- %s:" % (pad, c.name), "%s    Control: %s" % (pad, ctl)] + (["%s    Variant: %s" % (pad, variant)] if variant else [])
            props = control_props(c, presets)
            props.pop("TabIndex", None)
            if props:
                out_.append("%s    Properties:" % pad)
                for k, v in props.items():
                    out_ += _block(k, v, ind + 6)
            if kids.get(c.name):
                out_.append("%s    Children:" % pad)
                for ch in kids[c.name]:
                    out_ += emit(ch, ind + 6)
            return out_
        for c in kids.get("Screen", []):
            lines += emit(c, 6)
        text = "\n".join(lines) + "\n"
        body = "\n".join(l for l in text.split("\n") if not l.startswith("#"))
        for bad in (r"\bic_\w+_24_regular\b", r"\bvarTheme", r"\bvarSpacing\b", r"\bvarDark\b", r"\bvarBreakpoint\w*", r"Image@", r"\bThisItem\.Icon"):
            if re.search(bad, body):
                raise ValueError("%s paste variant still contains %s" % (sc["name"], bad))
        for ref in set(re.findall(r"\b((?:con|gal|lbl|txt|dd|dp|rdo|btn|ico|cmb|chk|att)[A-Z][A-Za-z0-9]*_[A-Z][a-z])\b", body)):
            if ref.startswith("ico"):
                raise ValueError("%s paste variant references removed control %s" % (sc["name"], ref))
        with open(os.path.join(d, sc["name"] + ".pa.yaml"), "w", encoding="utf-8") as fh:
            fh.write(text)
        rows.append("| %d | `%s` | `app/src/paste/%s.pa.yaml` | %d |" % (sc["code"], sc["name"], sc["name"], len(ctls)))
    with open(os.path.join(d, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(README.format(app=LIVE_APP_ID, env=LIVE_ENVIRONMENT_ID, rows="\n".join(rows)))
    appctx.MODE = "ALL"

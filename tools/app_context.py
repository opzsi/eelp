"""Build mode and shared constants of the canvas app specification: MODE (ALL, SP or DV, set by
build_app_spec.build_all), breakpoints, the icon registry, the Fluent design tokens (light and dark),
layout formulas and small text helpers."""
from schema import *


MODE = "ALL"  # ALL | SP | DV, set by build_all()
BP_PHONE, BP_TABLET = 640, 1024
PANEL_WIDTH = 360  # right detail panel, tablet and desktop

# ------------------------------------------------------------------ Fluent icon registry (app/media, one light and one dark file per icon)
ICONS = {  # key -> (media name, native fallback, use)
    "Board": ("ic_board_24_regular", "Icon.Waffle", "Operations overview navigation and header"),
    "Home": ("ic_home_24_regular", "Icon.Home", "Home navigation, header and breadcrumb root"),
    "CalendarAdd": ("ic_calendar_add_24_regular", "Icon.AddDocument", "Leave register and new leave request"),
    "DocumentBulletList": ("ic_document_bullet_list_24_regular", "Icon.DetailList", "Record detail and field lists"),
    "Money": ("ic_money_24_regular", "Icon.Money", "Expense register and expense claim"),
    "CheckmarkCircle": ("ic_checkmark_circle_24_regular", "Icon.CheckBadge", "Approvals inbox"),
    "ArrowSync": ("ic_arrow_sync_24_regular", "Icon.Reload", "Refresh data"),
    "Send": ("ic_send_24_regular", "Icon.Send", "Submit actions and Submit draft"),
    "ArrowReset": ("ic_arrow_reset_24_regular", "Icon.Undo", "Clear form and clear filters"),
    "Settings": ("ic_settings_24_regular", "Icon.Settings", "Administration diagnostics"),
    "DismissCircle": ("ic_dismiss_circle_24_regular", "Icon.CancelBadge", "Cancel a claim, a new hire request or a visit; report an asset lost"),
    "CalendarCancel": ("ic_calendar_cancel_24_regular", "Icon.Cancel", "Cancel a leave request"),
    "Laptop": ("ic_laptop_24_regular", "Icon.Devices", "Assets"),
    "People": ("ic_people_24_regular", "Icon.People", "Visitors"),
    "Document": ("ic_document_24_regular", "Icon.Page", "Documents and attachments"),
    "PersonAdd": ("ic_person_add_24_regular", "Icon.AddUser", "Onboarding and new hire request"),
    "Warning": ("ic_warning_24_regular", "Icon.Warning", "Error and blocking messages"),
    "Checkmark": ("ic_checkmark_24_regular", "Icon.Check", "Save, record return, mark complete"),
    # ---- release 1.3: application shell, grids, record detail
    "TaskList": ("ic_task_list_24_regular", "Icon.BulletedList", "My work"),
    "Search": ("ic_search_24_regular", "Icon.Search", "Search boxes"),
    "Filter": ("ic_filter_24_regular", "Icon.Filter", "Filter chips and views"),
    "ArrowSort": ("ic_arrow_sort_24_regular", "Icon.Sort", "Sort order"),
    "WeatherMoon": ("ic_weather_moon_24_regular", "Icon.HalfFilledCircle", "Switch to night mode"),
    "WeatherSunny": ("ic_weather_sunny_24_regular", "Icon.Lightbulb", "Switch to day mode"),
    "History": ("ic_history_24_regular", "Icon.Clock", "Audit timeline"),
    "PanelRight": ("ic_panel_right_24_regular", "Icon.DockRight", "Right detail panel"),
    "Open": ("ic_open_24_regular", "Icon.NewWindow", "Open a record or an external page"),
    "ArrowLeft": ("ic_arrow_left_24_regular", "Icon.ArrowLeft", "Back"),
    "Clock": ("ic_clock_24_regular", "Icon.Clock", "Service level (SLA) and due dates"),
    "ArrowEnter": ("ic_arrow_enter_24_regular", "Icon.Enter", "Record visitor arrival (check in)"),
    "ArrowExit": ("ic_arrow_exit_24_regular", "Icon.Exit", "Record visitor departure (check out)"),
    "DocumentCheckmark": ("ic_document_checkmark_24_regular", "Icon.DocumentWithContent", "Acknowledge a document"),
    "Mail": ("ic_mail_24_regular", "Icon.Mail", "Email selected submitters"),
    "Add": ("ic_add_24_regular", "Icon.Add", "Create a new record"),
    "Info": ("ic_info_24_regular", "Icon.Information", "Empty states and guidance"),
    "Database": ("ic_database_24_regular", "Icon.Database", "Data source and collection diagnostics"),
}
DARK_PREFIX = "ic_dark_"  # dark variant: ic_home_24_regular -> ic_dark_home_24_regular (light strokes for the night theme)


def dark(media):
    return DARK_PREFIX + media[len("ic_"):]


def M(n):
    """Image formula of a Fluent icon: the light drawing in day mode, the dark-theme drawing in night mode."""
    m = ICONS[n][0]
    return "If(varDark, %s, %s)" % (dark(m), m)


# ------------------------------------------------------------------ Fluent design tokens (light = webLightTheme, dark = webDarkTheme equivalents)
TOKENS = [  # name, light, dark, role
    ("Accent", "#0F6CBD", "#479EF5", "Brand foreground: links, metrics, selected navigation text"),
    ("AccentFill", "#0F6CBD", "#115EA3", "Primary button and selected chip fill"),
    ("AccentHover", "#115EA3", "#0F6CBD", "Primary button hover fill"),
    ("AccentPressed", "#0C3B5E", "#0C3B5E", "Primary button pressed fill"),
    ("OnAccent", "#FFFFFF", "#FFFFFF", "Text and icons on AccentFill and DangerFill"),
    ("Focus", "#0C3B5E", "#FFFFFF", "Keyboard focus indicator (2 px)"),
    ("Text", "#242424", "#FFFFFF", "Primary text"),
    ("Subtle", "#616161", "#D6D6D6", "Secondary text, captions"),
    ("Surface", "#FFFFFF", "#292929", "Cards, header, navigation, inputs, detail panel"),
    ("Background", "#F5F5F5", "#1F1F1F", "Page background, read-only values"),
    ("SurfaceAlt", "#FAFAFA", "#333333", "Grid header row and alternate rows"),
    ("Selected", "#EBF3FC", "#082338", "Selected row, selected navigation item, information tint"),
    ("Stroke", "#E0E0E0", "#525252", "Dividers only"),
    ("StrokeAccessible", "#616161", "#ADADAD", "Input borders (3:1 non-text contrast)"),
    ("Danger", "#B10E1C", "#E37D80", "Error text and rejected status"),
    ("DangerFill", "#B10E1C", "#C50F1F", "Danger button fill"),
    ("DangerBg", "#FDF3F4", "#3B0509", "Rejected, error and overdue status pill"),
    ("Success", "#107C10", "#54B054", "Approved, completed and on-track text"),
    ("SuccessBg", "#F1FAF1", "#052505", "Approved, completed and on-track status pill"),
    ("Warning", "#BC4B09", "#FAA06B", "Submitted, due soon and expiring text"),
    ("WarningBg", "#FFF9F5", "#411200", "Submitted, due soon and expiring status pill"),
    ("NeutralBg", "#F0F0F0", "#383838", "Draft, cancelled and other neutral status pill"),
]
LIGHT = {n: l for n, l, d, r in TOKENS}
DARKT = {n: d for n, l, d, r in TOKENS}
SPACING = [("XS", 4), ("S", 8), ("M", 12), ("L", 16), ("XL", 24), ("XXL", 32)]
RADIUS = [("Radius", 8), ("RadiusSmall", 4), ("RadiusPill", 12)]
TYPE_RAMP = [  # Fluent style, size, line height, weight, preset
    ("Title 2", 28, 36, "Semibold", "Label.Metric"), ("Title 3", 24, 32, "Semibold", "Label.Display"),
    ("Subtitle 1", 20, 28, "Semibold", "Label.Title"), ("Subtitle 2", 16, 22, "Semibold", "Label.Heading"),
    ("Body 1 Strong", 14, 20, "Semibold", "Label.Strong"), ("Body 1", 14, 20, "Regular", "Label.Body, Label.ReadOnly, buttons, inputs"),
    ("Caption 1", 12, 16, "Regular", "Label.Caption, Label.Status, Label.Pill"),
]


def theme_record(t):
    cols = ", ".join('%s: ColorValue("%s")' % (n, t[n]) for n, _, _, _ in TOKENS)
    return "{%s, %s}" % (cols, ", ".join("%s: %d" % r for r in RADIUS))


COLS4 = "With({n: If(App.Width >= varBreakpointTablet, 4, App.Width >= varBreakpointPhone, 2, 1)}, RoundDown((Parent.Width - varSpacing.L * (n - 1)) / n, 0))"
COLS3 = "With({n: If(App.Width >= varBreakpointTablet, 3, App.Width >= varBreakpointPhone, 2, 1)}, RoundDown((Parent.Width - varSpacing.L * (n - 1)) / n, 0))"
COLS2 = "With({n: If(App.Width >= varBreakpointTablet, 2, 1)}, RoundDown((Parent.Width - varSpacing.L * (n - 1)) / n, 0))"
WRAP2 = "If(App.Width >= varBreakpointTablet, 2, 1)"
PAD = "If(App.Width < varBreakpointPhone, varSpacing.M, varSpacing.XL)"
DATE = '"dd mmm yyyy"'
DATETIME = '"dd mmm yyyy hh:mm"'


def money(a, c):
    """Currency formatting rule: ISO 4217 code after the amount; IDR without decimals, other currencies two decimals."""
    return 'Text(%s, If(%s = "IDR", "#,##0", "#,##0.00")) & " " & %s' % (a, c, c)


ERR_TAIL = '"Try again. If the problem continues, contact the EELP Administrators group and quote this detail: " & FirstError.Message'


def lines(*ls):
    return "\n".join(ls)


def sel(all_, sp, dv):
    return {"ALL": all_, "SP": sp, "DV": dv}[MODE]

"""Build mode and shared constants of the canvas app specification: MODE (ALL, SP or DV, set by
build_app_spec.build_all), breakpoints, the icon registry, layout formulas and small text helpers."""
from schema import *


MODE = "ALL"  # ALL | SP | DV, set by build_all()
BP_PHONE, BP_TABLET = 640, 1024

# ------------------------------------------------------------------ Fluent icon registry (18 files in app/media)
ICONS = {  # key -> (media name, native fallback, use)
    "Board": ("ic_board_24_regular", "Icon.Waffle", "Operations Overview navigation and header"),
    "Home": ("ic_home_24_regular", "Icon.Home", "Home navigation and header"),
    "CalendarAdd": ("ic_calendar_add_24_regular", "Icon.AddDocument", "New leave request"),
    "DocumentBulletList": ("ic_document_bullet_list_24_regular", "Icon.DetailList", "My requests"),
    "Money": ("ic_money_24_regular", "Icon.Money", "Expense claim"),
    "CheckmarkCircle": ("ic_checkmark_circle_24_regular", "Icon.CheckBadge", "Approvals"),
    "ArrowSync": ("ic_arrow_sync_24_regular", "Icon.Reload", "Refresh data"),
    "Send": ("ic_send_24_regular", "Icon.Send", "Submit actions and Submit draft"),
    "ArrowReset": ("ic_arrow_reset_24_regular", "Icon.Undo", "Reset form"),
    "Settings": ("ic_settings_24_regular", "Icon.Settings", "Administration diagnostics"),
    "DismissCircle": ("ic_dismiss_circle_24_regular", "Icon.CancelBadge", "Cancel a claim, a new hire request or a visit; report an asset lost"),
    "CalendarCancel": ("ic_calendar_cancel_24_regular", "Icon.Cancel", "Cancel a leave request"),
    "Laptop": ("ic_laptop_24_regular", "Icon.Devices", "Assets"),
    "People": ("ic_people_24_regular", "Icon.People", "Visitors"),
    "Document": ("ic_document_24_regular", "Icon.Page", "Documents and attachments"),
    "PersonAdd": ("ic_person_add_24_regular", "Icon.AddUser", "Onboarding"),
    "Warning": ("ic_warning_24_regular", "Icon.Warning", "Error and blocking messages"),
    "Checkmark": ("ic_checkmark_24_regular", "Icon.Check", "Save, record arrival or return"),
}
M = lambda n: ICONS[n][0]

COLS3 = "With({n: If(App.Width >= varBreakpointTablet, 3, App.Width >= varBreakpointPhone, 2, 1)}, RoundDown((Parent.Width - varSpacing.L * (n - 1)) / n, 0))"
COLS2 = "With({n: If(App.Width >= varBreakpointTablet, 2, 1)}, RoundDown((Parent.Width - varSpacing.L * (n - 1)) / n, 0))"
WRAP2 = "If(App.Width >= varBreakpointTablet, 2, 1)"
PAD = "If(App.Width < varBreakpointPhone, varSpacing.M, varSpacing.XL)"
DATE = '"dd mmm yyyy"'


def money(a, c):
    """Currency formatting rule: ISO 4217 code after the amount; IDR without decimals, other currencies two decimals."""
    return 'Text(%s, If(%s = "IDR", "#,##0", "#,##0.00")) & " " & %s' % (a, c, c)


ERR_TAIL = '"Try again. If the problem continues, contact the EELP Administrators group and quote this detail: " & FirstError.Message'


def lines(*ls):
    return "\n".join(ls)


def sel(all_, sp, dv):
    return {"ALL": all_, "SP": sp, "DV": dv}[MODE]

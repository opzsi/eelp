"""Fluent presets, Creator Kit component choices and contrast computation of the app specification."""
from app_context import *

_R = lambda t: [("RadiusTopLeft", t), ("RadiusTopRight", t), ("RadiusBottomLeft", t), ("RadiusBottomRight", t)]
_H = ("Height", "If(App.Width < varBreakpointPhone, 44, 40)")
_FOCUS = [("FocusedBorderColor", "varTheme.Focus"), ("FocusedBorderThickness", "2")]
_FONT = ("Font", "Font.'Segoe UI'")

PRESETS = [
    ("Root", [("Fill", "varTheme.Background"), ("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "0")]),
    ("Header", [("Fill", "varTheme.Surface"), ("DropShadow", "DropShadow.Light"), ("Height", "56"), ("LayoutAlignItems", "LayoutAlignItems.Center"), ("LayoutGap", "varSpacing.M"), ("PaddingLeft", "varSpacing.L"), ("PaddingRight", "varSpacing.L")]),
    ("CommandBar", [("Fill", "varTheme.Surface"), ("Height", "If(App.Width < varBreakpointPhone, 56, 48)"), ("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutAlignItems", "LayoutAlignItems.Center"), ("LayoutGap", "varSpacing.S"),
                    ("LayoutOverflowX", "LayoutOverflow.Scroll"), ("PaddingLeft", "varSpacing.L"), ("PaddingRight", "varSpacing.L"), ("BorderColor", "varTheme.Stroke"), ("BorderThickness", "1")]),
    ("Shell", [("LayoutDirection", "LayoutDirection.Horizontal"), ("FillPortions", "1"), ("LayoutGap", "0")]),
    ("Content", [("FillPortions", "1"), ("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "varSpacing.L"), ("LayoutOverflowY", "LayoutOverflow.Scroll"), ("PaddingTop", PAD), ("PaddingBottom", PAD), ("PaddingLeft", PAD), ("PaddingRight", PAD)]),
    ("Panel", [("Fill", "varTheme.Surface"), ("Width", str(PANEL_WIDTH)), ("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "varSpacing.M"), ("LayoutOverflowY", "LayoutOverflow.Scroll"),
               ("PaddingTop", "varSpacing.L"), ("PaddingBottom", "varSpacing.L"), ("PaddingLeft", "varSpacing.L"), ("PaddingRight", "varSpacing.L"), ("BorderColor", "varTheme.Stroke"), ("BorderThickness", "1"), ("DropShadow", "DropShadow.Regular")]),
    ("Card", [("Fill", "varTheme.Surface"), ("DropShadow", "DropShadow.Regular")] + _R("varTheme.Radius") + [("PaddingTop", "varSpacing.L"), ("PaddingBottom", "varSpacing.L"), ("PaddingLeft", "varSpacing.L"), ("PaddingRight", "varSpacing.L"), ("LayoutGap", "varSpacing.S"), ("LayoutDirection", "LayoutDirection.Vertical"), ("Width", "Parent.Width")]),
    ("Tile", [("Fill", "varTheme.Surface"), ("DropShadow", "DropShadow.Regular")] + _R("varTheme.Radius") + [("PaddingTop", "varSpacing.M"), ("PaddingBottom", "varSpacing.M"), ("PaddingLeft", "varSpacing.L"), ("PaddingRight", "varSpacing.L"), ("LayoutGap", "varSpacing.XS"), ("LayoutDirection", "LayoutDirection.Vertical"), ("Height", "120")]),
    ("Wrap", [("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutWrap", "true"), ("LayoutGap", "varSpacing.L"), ("Width", "Parent.Width")]),
    ("Row", [("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutWrap", "true"), ("LayoutGap", "varSpacing.S"), ("LayoutAlignItems", "LayoutAlignItems.Center")]),
    ("Toolbar", [("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutWrap", "true"), ("LayoutGap", "varSpacing.S"), ("LayoutAlignItems", "LayoutAlignItems.Center"), ("Width", "Parent.Width")]),
    ("Field", [("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "varSpacing.XS")]),
    ("Label.Display", [_FONT, ("FontWeight", "FontWeight.Semibold"), ("Size", "24"), ("Color", "varTheme.Text")]),
    ("Label.Title", [_FONT, ("FontWeight", "FontWeight.Semibold"), ("Size", "20"), ("Color", "varTheme.Text")]),
    ("Label.Heading", [_FONT, ("FontWeight", "FontWeight.Semibold"), ("Size", "16"), ("Color", "varTheme.Text")]),
    ("Label.Strong", [_FONT, ("FontWeight", "FontWeight.Semibold"), ("Size", "14"), ("Color", "varTheme.Text")]),
    ("Label.Body", [_FONT, ("Size", "14"), ("Color", "varTheme.Text")]),
    ("Label.ReadOnly", [_FONT, ("Size", "14"), ("Color", "varTheme.Text"), ("Fill", "varTheme.Background"), ("PaddingLeft", "varSpacing.S"), _H, ("Width", "Parent.Width")]),
    ("Label.Caption", [_FONT, ("Size", "12"), ("Color", "varTheme.Subtle")]),
    ("Label.Metric", [_FONT, ("FontWeight", "FontWeight.Semibold"), ("Size", "28"), ("Color", "varTheme.Accent")]),
    ("Label.Status", [_FONT, ("FontWeight", "FontWeight.Semibold"), ("Size", "12")]),
    ("Label.Pill", [_FONT, ("FontWeight", "FontWeight.Semibold"), ("Size", "12"), ("Align", "Align.Center"), ("Height", "24"), ("PaddingLeft", "varSpacing.S"), ("PaddingRight", "varSpacing.S"), ("AutoWidth", "true")] + _R("varTheme.RadiusPill")),
    ("Label.Error", [_FONT, ("Size", "14"), ("Color", "varTheme.Danger"), ("Fill", "varTheme.DangerBg"), ("PaddingLeft", "varSpacing.S"), ("PaddingRight", "varSpacing.S")]),
    ("Label.GridHeader", [_FONT, ("FontWeight", "FontWeight.Semibold"), ("Size", "12"), ("Color", "varTheme.Subtle"), ("Fill", "varTheme.SurfaceAlt"), ("Height", "32"), ("PaddingLeft", "varSpacing.S")]),
    ("Button.Primary", [_FONT, ("Size", "14"), ("Fill", "varTheme.AccentFill"), ("Color", "varTheme.OnAccent"), ("HoverFill", "varTheme.AccentHover"), ("PressedFill", "varTheme.AccentPressed"), ("BorderThickness", "0")] + _R("varTheme.RadiusSmall") + [_H] + _FOCUS),
    ("Button.Secondary", [_FONT, ("Size", "14"), ("Fill", "varTheme.Surface"), ("Color", "varTheme.Accent"), ("BorderColor", "varTheme.Accent"), ("BorderThickness", "1"), ("HoverFill", "varTheme.Selected"), ("PressedFill", "varTheme.Selected")] + _R("varTheme.RadiusSmall") + [_H] + _FOCUS),
    ("Button.Subtle", [_FONT, ("Size", "14"), ("Fill", "RGBA(0, 0, 0, 0)"), ("Color", "varTheme.Accent"), ("BorderThickness", "0"), ("HoverFill", "varTheme.Selected"), ("PressedFill", "varTheme.Selected"), _H] + _FOCUS),
    ("Button.Danger", [_FONT, ("Size", "14"), ("Fill", "varTheme.DangerFill"), ("Color", "varTheme.OnAccent"), ("HoverFill", "ColorFade(varTheme.DangerFill, -10%)"), ("PressedFill", "ColorFade(varTheme.DangerFill, -20%)"), ("BorderThickness", "0")] + _R("varTheme.RadiusSmall") + [_H] + _FOCUS),
    ("Button.Command", [_FONT, ("Size", "14"), ("Fill", "RGBA(0, 0, 0, 0)"), ("Color", "varTheme.Text"), ("BorderThickness", "0"), ("HoverFill", "varTheme.Selected"), ("PressedFill", "varTheme.Selected"), _H, ("AutoWidth", "true")] + _FOCUS),
    ("Button.Chip", [_FONT, ("Size", "12"), ("Height", "32"), ("BorderColor", "varTheme.StrokeAccessible"), ("BorderThickness", "1")] + _R("varTheme.RadiusPill") + _FOCUS),
    ("Input", [_FONT, ("Size", "14"), ("Color", "varTheme.Text"), ("Fill", "varTheme.Surface"), ("BorderColor", "varTheme.StrokeAccessible"), ("HoverBorderColor", "varTheme.Accent"), ("BorderThickness", "1"), _H] + _R("varTheme.RadiusSmall") + [("Width", "Parent.Width")] + _FOCUS),
    ("Input.Search", [_FONT, ("Size", "14"), ("Color", "varTheme.Text"), ("Fill", "varTheme.Surface"), ("BorderColor", "varTheme.StrokeAccessible"), ("BorderThickness", "1"), _H, ("Width", "If(App.Width < varBreakpointPhone, Parent.Width, 320)"),
                      ("DelayOutput", "true")] + _R("varTheme.RadiusSmall") + _FOCUS),
    ("Input.Compact", [_FONT, ("Size", "14"), ("Color", "varTheme.Text"), ("Fill", "varTheme.Surface"), ("BorderColor", "varTheme.StrokeAccessible"), ("BorderThickness", "1"), _H, ("Width", "200")] + _R("varTheme.RadiusSmall") + _FOCUS),
    ("Input.Attachment", [("Width", "Parent.Width"), ("Height", "If(App.Width < varBreakpointPhone, 120, 96)")]),
    ("Input.Check", [_FONT, ("Size", "14"), ("Color", "varTheme.Text"), ("CheckboxBorderColor", "varTheme.StrokeAccessible"), ("CheckmarkFill", "varTheme.OnAccent"), ("CheckboxBackgroundFill", "If(Self.Value, varTheme.AccentFill, varTheme.Surface)"), ("Height", "If(App.Width < varBreakpointPhone, 56, 44)"), ("Width", "Parent.Width")]),
    ("Input.RowCheck", [("CheckboxBorderColor", "varTheme.StrokeAccessible"), ("CheckmarkFill", "varTheme.OnAccent"), ("CheckboxBackgroundFill", "If(Self.Value, varTheme.AccentFill, varTheme.Surface)"), ("Width", "44"), ("Height", "44"), ("Text", '""')]),
    ("Gallery.List", [("Width", "Parent.Width"), ("TemplateFill", "If(ThisItem.IsSelected, varTheme.Selected, varTheme.Surface)"), ("TemplatePadding", "varSpacing.S"), ("ShowScrollbar", "true")]),
    ("Gallery.Grid", [("Width", "Parent.Width"), ("TemplateFill", "If(ThisItem.IsSelected, varTheme.Selected, varTheme.Surface)"), ("TemplatePadding", "0"), ("TemplateSize", "If(App.Width < varBreakpointPhone, 112, 64)"), ("ShowScrollbar", "true"),
                      ("Height", "If(App.Width < varBreakpointPhone, 560, 520)")]),
    ("Gallery.Cards", [("Width", "Parent.Width"), ("TemplateFill", "varTheme.Surface"), ("TemplatePadding", "varSpacing.S")]),
    ("Gallery.Chips", [("Width", "Parent.Width"), ("Height", "40"), ("TemplateSize", "168"), ("TemplatePadding", "varSpacing.XS"), ("ShowScrollbar", "false"), ("TemplateFill", "RGBA(0, 0, 0, 0)")]),
    ("Gallery.Tabs", [("Width", "Parent.Width"), ("Height", "44"), ("TemplateSize", "136"), ("TemplatePadding", "0"), ("TemplateFill", "If(ThisItem.IsSelected, varTheme.Selected, RGBA(0, 0, 0, 0))")]),
    ("Gallery.Timeline", [("Width", "Parent.Width"), ("TemplateSize", "72"), ("TemplatePadding", "varSpacing.S"), ("TemplateFill", "varTheme.Surface"), ("Height", "480")]),
    ("Nav.Side", [("Fill", "varTheme.Surface"), ("TemplatePadding", "varSpacing.XS"), ("BorderColor", "varTheme.Stroke"), ("BorderThickness", "1")]),
    ("Nav.Bottom", [("Fill", "varTheme.Surface"), ("Height", "56"), ("Width", "Parent.Width"), ("TemplatePadding", "varSpacing.S"), ("TemplateFill", "RGBA(0, 0, 0, 0)")]),
    ("Icon.Header", [("Width", "24"), ("Height", "24")]), ("Icon.Nav", [("Width", "24"), ("Height", "24")]), ("Icon.Action", [("Width", "20"), ("Height", "20")]),
    ("Icon.Card", [("Width", "24"), ("Height", "24")]), ("Icon.Empty", [("Width", "48"), ("Height", "48")]),
    ("Hidden", [("Visible", "false")]),
]
CK = {  # control type -> (Creator Kit component per the components overview, fallback). Property mappings are deliberately not stated.
    "Button": ("Button", "Native Button with adjacent `ico*` Image"),
    "Text input": ("Text box", "Native Text input"),
    "Text input (multiline)": ("Text box (multiline)", "Native Text input, Mode Multiline"),
    "Dropdown": ("Dropdown", "Native Dropdown"),
    "Combo box": ("None (native Combo box searches the directory)", "Native Combo box"),
    "Date picker": ("Date picker", "Native Date picker"),
    "Radio": ("Choice group", "Native Radio"),
    "Check box": ("Checkbox", "Native Check box"),
    "Attachments (modern)": ("None (modern Attachments control)", "Classic Attachments control copied from a form"),
    "Label": ("Label", "Native Label"),
    "Image": ("None (Fluent System Icons SVG)", "Native Icon control (`Icon.*` fallback in section 3.1)"),
    "Gallery (vertical)": ("Details list (for grids) or none (native Gallery)", "Native Gallery"),
    "Gallery (horizontal)": ("Pivot (for tabs and chips) or none (native Gallery)", "Native Gallery"),
    "Horizontal container": ("None (native container)", "Native container"),
    "Vertical container": ("None (native container)", "Native container"),
}


def _pairs(mode, t):
    rows = [("Text on Background", "Text", "Background"), ("Text on Surface", "Text", "Surface"), ("Subtle text on Surface", "Subtle", "Surface"),
            ("Subtle text on Background", "Subtle", "Background"), ("Accent on Surface", "Accent", "Surface"), ("Accent on Background", "Accent", "Background"),
            ("OnAccent on AccentFill (primary button)", "OnAccent", "AccentFill"), ("OnAccent on AccentHover", "OnAccent", "AccentHover"),
            ("OnAccent on AccentPressed", "OnAccent", "AccentPressed"), ("Danger on Surface", "Danger", "Surface"), ("OnAccent on DangerFill (danger button)", "OnAccent", "DangerFill"),
            ("Success on Surface", "Success", "Surface"), ("Warning on Surface", "Warning", "Surface"), ("Accent on Selected (selected navigation and row)", "Accent", "Selected"),
            ("Text on Selected (selected row)", "Text", "Selected"), ("Text on SurfaceAlt (grid header)", "Text", "SurfaceAlt"), ("Subtle on SurfaceAlt (grid header)", "Subtle", "SurfaceAlt"),
            ("Success on SuccessBg (status pill)", "Success", "SuccessBg"), ("Danger on DangerBg (status pill, error label)", "Danger", "DangerBg"),
            ("Warning on WarningBg (status pill)", "Warning", "WarningBg"), ("Text on NeutralBg (status pill)", "Text", "NeutralBg"),
            ("StrokeAccessible on Surface (input border)", "StrokeAccessible", "Surface"), ("Focus on Surface (focus border)", "Focus", "Surface")]
    return [("%s: %s" % (mode, n), t[f], t[b]) for n, f, b in rows]


PAIRS = _pairs("Day", LIGHT) + _pairs("Night", DARKT)


def _lum(h):
    h = h.lstrip("#")
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = [f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = sorted([_lum(a), _lum(b)], reverse=True)
    return (x + 0.05) / (y + 0.05)

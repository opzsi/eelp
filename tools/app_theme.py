"""Fluent presets, Creator Kit component choices and contrast computation of the app specification."""
from app_context import *


PRESETS = [
    ("Root", [("Fill", "varTheme.Background"), ("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "0")]),
    ("Header", [("Fill", "varTheme.Surface"), ("DropShadow", "DropShadow.Light"), ("Height", "56"), ("LayoutAlignItems", "LayoutAlignItems.Center"), ("LayoutGap", "varSpacing.M"), ("PaddingLeft", "varSpacing.L"), ("PaddingRight", "varSpacing.L")]),
    ("Shell", [("LayoutDirection", "LayoutDirection.Horizontal"), ("FillPortions", "1"), ("LayoutGap", "0")]),
    ("Content", [("FillPortions", "1"), ("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "varSpacing.L"), ("LayoutOverflowY", "LayoutOverflow.Scroll"), ("PaddingTop", PAD), ("PaddingBottom", PAD), ("PaddingLeft", PAD), ("PaddingRight", PAD)]),
    ("Card", [("Fill", "varTheme.Surface"), ("DropShadow", "DropShadow.Regular"), ("RadiusTopLeft", "varTheme.Radius"), ("RadiusTopRight", "varTheme.Radius"), ("RadiusBottomLeft", "varTheme.Radius"), ("RadiusBottomRight", "varTheme.Radius"), ("PaddingTop", "varSpacing.L"), ("PaddingBottom", "varSpacing.L"), ("PaddingLeft", "varSpacing.L"), ("PaddingRight", "varSpacing.L"), ("LayoutGap", "varSpacing.S"), ("LayoutDirection", "LayoutDirection.Vertical"), ("Width", "Parent.Width")]),
    ("Wrap", [("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutWrap", "true"), ("LayoutGap", "varSpacing.L"), ("Width", "Parent.Width")]),
    ("Row", [("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutWrap", "true"), ("LayoutGap", "varSpacing.S"), ("LayoutAlignItems", "LayoutAlignItems.Center")]),
    ("Field", [("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "varSpacing.XS")]),
    ("Label.Title", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "20"), ("Color", "varTheme.Text")]),
    ("Label.Heading", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "16"), ("Color", "varTheme.Text")]),
    ("Label.Body", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text")]),
    ("Label.ReadOnly", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text"), ("Fill", "varTheme.Background"), ("PaddingLeft", "varSpacing.S"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("Width", "Parent.Width")]),
    ("Label.Caption", [("Font", "Font.'Segoe UI'"), ("Size", "12"), ("Color", "varTheme.Subtle")]),
    ("Label.Metric", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "28"), ("Color", "varTheme.Accent")]),
    ("Label.Status", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "12")]),
    ("Label.Error", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Danger")]),
    ("Button.Primary", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "varTheme.Accent"), ("Color", "varTheme.Surface"), ("HoverFill", "varTheme.AccentHover"), ("PressedFill", "varTheme.AccentPressed"), ("BorderThickness", "0"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Button.Secondary", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "varTheme.Surface"), ("Color", "varTheme.Accent"), ("BorderColor", "varTheme.Accent"), ("BorderThickness", "1"), ("HoverFill", "ColorFade(varTheme.Accent, 90%)"), ("PressedFill", "ColorFade(varTheme.Accent, 80%)"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Button.Subtle", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "RGBA(0, 0, 0, 0)"), ("Color", "varTheme.Accent"), ("BorderThickness", "0"), ("HoverFill", "ColorFade(varTheme.Accent, 90%)"), ("PressedFill", "ColorFade(varTheme.Accent, 80%)"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Button.Danger", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "varTheme.Danger"), ("Color", "varTheme.Surface"), ("HoverFill", "ColorFade(varTheme.Danger, -10%)"), ("PressedFill", "ColorFade(varTheme.Danger, -20%)"), ("BorderThickness", "0"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Input", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text"), ("Fill", "varTheme.Surface"), ("BorderColor", "varTheme.StrokeAccessible"), ("HoverBorderColor", "varTheme.Accent"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2"), ("BorderThickness", "1"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Width", "Parent.Width")]),
    ("Input.Attachment", [("Width", "Parent.Width"), ("Height", "If(App.Width < varBreakpointPhone, 120, 96)")]),
    ("Input.Check", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text"), ("CheckboxBorderColor", "varTheme.StrokeAccessible"), ("CheckmarkFill", "varTheme.Surface"), ("CheckboxBackgroundFill", "If(Self.Value, varTheme.Accent, varTheme.Surface)"), ("Height", "If(App.Width < varBreakpointPhone, 56, 44)"), ("Width", "Parent.Width")]),
    ("Gallery.List", [("Width", "Parent.Width"), ("TemplateFill", "varTheme.Surface"), ("TemplatePadding", "varSpacing.S"), ("ShowScrollbar", "true")]),
    ("Gallery.Cards", [("Width", "Parent.Width"), ("TemplateFill", "varTheme.Surface"), ("TemplatePadding", "varSpacing.S")]),
    ("Nav.Side", [("Fill", "varTheme.Surface"), ("TemplatePadding", "varSpacing.S")]),
    ("Nav.Bottom", [("Fill", "varTheme.Surface"), ("Height", "56"), ("Width", "Parent.Width"), ("TemplatePadding", "varSpacing.S"), ("TemplateFill", "RGBA(0, 0, 0, 0)")]),
    ("Icon.Header", [("Width", "24"), ("Height", "24")]), ("Icon.Nav", [("Width", "24"), ("Height", "24")]), ("Icon.Action", [("Width", "20"), ("Height", "20")]),
    ("Icon.Card", [("Width", "24"), ("Height", "24")]),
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
    "Gallery (vertical)": ("None (native Gallery)", "Native Gallery"),
    "Gallery (horizontal)": ("None (native Gallery)", "Native Gallery"),
    "Horizontal container": ("None (native container)", "Native container"),
    "Vertical container": ("None (native container)", "Native container"),
}

PAIRS = [("Text on Background", "#242424", "#F5F5F5"), ("Text on Surface", "#242424", "#FFFFFF"), ("Subtle text on Surface", "#616161", "#FFFFFF"),
         ("Subtle text on Background", "#616161", "#F5F5F5"), ("Accent on Surface", "#0F6CBD", "#FFFFFF"), ("Surface on Accent (primary button)", "#FFFFFF", "#0F6CBD"),
         ("Surface on AccentHover", "#FFFFFF", "#115EA3"), ("Surface on AccentPressed", "#FFFFFF", "#0C3B5E"), ("Danger on Surface", "#B10E1C", "#FFFFFF"),
         ("Surface on Danger (danger button)", "#FFFFFF", "#B10E1C"), ("Success on Surface", "#107C10", "#FFFFFF"), ("Warning on Surface", "#BC4B09", "#FFFFFF"),
         ("Text on Background (read-only value)", "#242424", "#F5F5F5"), ("Accent on accent tint (selected navigation)", "#0F6CBD", "#E7F0F8"),
         ("StrokeAccessible on Surface (input border)", "#616161", "#FFFFFF")]


def _lum(h):
    h = h.lstrip("#")
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = [f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = sorted([_lum(a), _lum(b)], reverse=True)
    return (x + 0.05) / (y + 0.05)

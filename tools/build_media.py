"""Writes the icon SVG files referenced by the app specification into app/media/: one day drawing (strokes in the Text
token #242424) and one night drawing (strokes #FFFFFF, file ic_dark_<name>_24_regular.svg) per icon.

The drawings are EELP equivalents made for this repository on a 24 x 24 grid with a 1.5 px stroke, in the style
of the Fluent 24 Regular set. They are not official Microsoft Fluent UI System Icons. app/media/NOTICE.md
records the licence and the replacement procedure."""
import os
from build_app_spec import ICONS
from app_context import dark

STROKE = 'fill="none" stroke="%s" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"'
DAY, NIGHT = "#242424", "#FFFFFF"
SHAPES = {
    "Board": '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M9.5 4v16M9.5 11.5H21"/>',
    "Home": '<path d="M3.75 10.5 12 3.75l8.25 6.75"/><path d="M5.75 9v10.25h4.5v-5.5h3.5v5.5h4.5V9"/>',
    "CalendarAdd": '<rect x="3" y="4.5" width="18" height="16" rx="2.5"/><path d="M3 9h18M8 3v3M16 3v3M12 12v6M9 15h6"/>',
    "DocumentBulletList": '<path d="M6.5 2.75h7.25l4.5 4.5v12.5a1.5 1.5 0 0 1-1.5 1.5h-10.25a1.5 1.5 0 0 1-1.5-1.5v-15.5a1.5 1.5 0 0 1 1.5-1.5z"/><path d="M13.5 3v4.5H18M8.5 12h.01M11 12h4.5M8.5 15.5h.01M11 15.5h4.5"/>',
    "Money": '<rect x="2.75" y="6" width="18.5" height="12" rx="2"/><circle cx="12" cy="12" r="2.75"/><path d="M6 9.25v.01M18 14.75v.01"/>',
    "CheckmarkCircle": '<circle cx="12" cy="12" r="9"/><path d="m8.25 12.25 2.5 2.5 5-5.25"/>',
    "ArrowSync": '<path d="M19.25 9A7.5 7.5 0 0 0 5.5 7.25M4.75 15a7.5 7.5 0 0 0 13.75 1.75"/><path d="M5.25 3.75v3.75H9M18.75 20.25V16.5H15"/>',
    "Send": '<path d="M3.5 4.25 20.5 12 3.5 19.75l2.75-7.75z"/><path d="M6.25 12h7.5"/>',
    "ArrowReset": '<path d="M4.75 9.75A7.5 7.5 0 1 1 6 16.25"/><path d="M4.5 4.75v5h5"/>',
    "Settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2.75v2.5M12 18.75v2.5M2.75 12h2.5M18.75 12h2.5M5.45 5.45l1.77 1.77M16.78 16.78l1.77 1.77M5.45 18.55l1.77-1.77M16.78 7.22l1.77-1.77"/><circle cx="12" cy="12" r="6.25"/>',
    "DismissCircle": '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6M15 9l-6 6"/>',
    "CalendarCancel": '<rect x="3" y="4.5" width="18" height="16" rx="2.5"/><path d="M3 9h18M8 3v3M16 3v3M9.75 12.75l4.5 4.5M14.25 12.75l-4.5 4.5"/>',
    "Laptop": '<rect x="4.5" y="5" width="15" height="10.5" rx="1.5"/><path d="M2.75 18.75h18.5"/>',
    "People": '<circle cx="9" cy="8" r="3.25"/><path d="M3.25 19.25a5.75 5.75 0 0 1 11.5 0"/><circle cx="16.75" cy="9" r="2.5"/><path d="M16.25 14a4.75 4.75 0 0 1 4.75 4.75"/>',
    "Document": '<path d="M6.5 2.75h7.25l4.5 4.5v12.5a1.5 1.5 0 0 1-1.5 1.5h-10.25a1.5 1.5 0 0 1-1.5-1.5v-15.5a1.5 1.5 0 0 1 1.5-1.5z"/><path d="M13.5 3v4.5H18"/>',
    "PersonAdd": '<circle cx="10" cy="7.75" r="3.75"/><path d="M3.75 20a6.25 6.25 0 0 1 9.5-5.35M18 14v6M15 17h6"/>',
    "Warning": '<path d="M10.3 4.2 2.9 17.5a1.9 1.9 0 0 0 1.7 2.75h14.8a1.9 1.9 0 0 0 1.7-2.75L13.7 4.2a1.95 1.95 0 0 0-3.4 0z"/><path d="M12 9.5v4.5M12 17v.01"/>',
    "Checkmark": '<path d="m4.75 12.75 4.5 4.5 10-10.5"/>',
    "TaskList": '<path d="M10 6.5h10M10 12h10M10 17.5h10"/><path d="m3.75 6.5 1.25 1.25 2.25-2.5M3.75 12l1.25 1.25 2.25-2.5M3.75 17.5l1.25 1.25 2.25-2.5"/>',
    "Search": '<circle cx="10.5" cy="10.5" r="6.25"/><path d="m15.25 15.25 5 5"/>',
    "Filter": '<path d="M3.75 5.75h16.5M6.75 12h10.5M9.75 18.25h4.5"/>',
    "ArrowSort": '<path d="M7.5 4v16M4 7.5 7.5 4 11 7.5M16.5 20V4M13 16.5l3.5 3.5 3.5-3.5"/>',
    "WeatherMoon": '<path d="M19.5 14.5A8 8 0 0 1 9.5 4.5a8 8 0 1 0 10 10z"/>',
    "WeatherSunny": '<circle cx="12" cy="12" r="4"/><path d="M12 2.75v2M12 19.25v2M2.75 12h2M19.25 12h2M5.46 5.46l1.41 1.41M17.13 17.13l1.41 1.41M5.46 18.54l1.41-1.41M17.13 6.87l1.41-1.41"/>',
    "History": '<path d="M4.75 12a7.25 7.25 0 1 0 2.12-5.13"/><path d="M4.5 3.75v3.5H8M12 8v4.25l2.75 1.75"/>',
    "PanelRight": '<rect x="3" y="4.5" width="18" height="15" rx="2"/><path d="M14.5 4.5v15"/>',
    "Open": '<path d="M13.5 4.25h6.25v6.25M19.75 4.25 11 13"/><path d="M17.75 14v4.25a1.5 1.5 0 0 1-1.5 1.5h-10.5a1.5 1.5 0 0 1-1.5-1.5V7.75a1.5 1.5 0 0 1 1.5-1.5H10"/>',
    "ArrowLeft": '<path d="M19.25 12H4.75M10.5 6.25 4.75 12l5.75 5.75"/>',
    "Clock": '<circle cx="12" cy="12" r="8.75"/><path d="M12 7v5.25l3.25 2"/>',
    "ArrowEnter": '<path d="M13.5 4.25h4.75a1.5 1.5 0 0 1 1.5 1.5v12.5a1.5 1.5 0 0 1-1.5 1.5H13.5"/><path d="M3.75 12h11M11 8.25 14.75 12 11 15.75"/>',
    "ArrowExit": '<path d="M10.5 4.25H5.75a1.5 1.5 0 0 0-1.5 1.5v12.5a1.5 1.5 0 0 0 1.5 1.5h4.75"/><path d="M9.25 12h11M16.5 8.25 20.25 12l-3.75 3.75"/>',
    "DocumentCheckmark": '<path d="M6.5 2.75h7.25l4.5 4.5v12.5a1.5 1.5 0 0 1-1.5 1.5h-10.25a1.5 1.5 0 0 1-1.5-1.5v-15.5a1.5 1.5 0 0 1 1.5-1.5z"/><path d="M13.5 3v4.5H18M8.75 14.25l2.25 2.25 4.25-4.5"/>',
    "Mail": '<rect x="2.75" y="5" width="18.5" height="14" rx="2"/><path d="m3.5 6.5 8.5 6.25 8.5-6.25"/>',
    "Add": '<path d="M12 4.75v14.5M4.75 12h14.5"/>',
    "Info": '<circle cx="12" cy="12" r="8.75"/><path d="M12 11v5.5M12 7.75v.01"/>',
    "Database": '<ellipse cx="12" cy="6" rx="7.25" ry="2.75"/><path d="M4.75 6v12c0 1.52 3.25 2.75 7.25 2.75s7.25-1.23 7.25-2.75V6M4.75 12c0 1.52 3.25 2.75 7.25 2.75s7.25-1.23 7.25-2.75"/>',
}


def svg(key, media, colour=DAY):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!-- %s.svg: EELP equivalent of the Fluent 24 Regular "%s" icon%s. Not an official Microsoft asset. MIT licence, see NOTICE.md. -->\n'
            '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-hidden="true">\n'
            '  <g %s>%s</g>\n</svg>\n' % (media, key, ", night drawing" if colour == NIGHT else "", STROKE % colour, SHAPES[key]))


NOTICE = """# Icon notice

GENERATED by tools/build.py (tools/build_media.py). Do not edit by hand.

## What these files are

The %d SVG files in this folder are **EELP equivalents** of icons from the Microsoft Fluent UI System Icons set
(24 px, Regular style): one day drawing per icon with the day `Text` token colour `#242424`, and one night drawing
(`ic_dark_<name>_24_regular.svg`) with the night `Text` token colour `#FFFFFF`. They were drawn for this repository on
a 24 x 24 grid with a 1.5 px stroke. They are **not** official Microsoft assets and must not be described as such.

| Day file | Night file | Fluent icon it stands in for |
|---|---|---|
%s

## Licence

The EELP equivalents are released under the MIT licence, the same licence the Microsoft Fluent UI System Icons
use (repository `microsoft/fluentui-system-icons`, MIT licence, copyright Microsoft Corporation). If you replace
the equivalents with the official icons, keep the Microsoft copyright and MIT notice with the files.

MIT licence: permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files, to deal in the software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense and sell copies, subject to the inclusion of
the copyright notice and this permission notice in all copies or substantial portions. The software is provided
"as is", without warranty of any kind.

## Replacing them with the official icons

1. Download `ic_fluent_<name>_24_regular.svg` for each row above from the official repository.
2. Rename each file to the media name in the first column (for example `ic_fluent_home_24_regular.svg` to `ic_home_24_regular.svg`);
   for the night file, recolour the strokes to `#FFFFFF` and use the name in the second column.
3. Replace the file in this folder and in the app's Media pane. Formulas reference the media name only, so nothing else changes.
4. Repeat the icon checks in `docs/visual-qa-checklist.md`.
"""


def build_media(out):
    d = os.path.join(out, "app", "media")
    os.makedirs(d, exist_ok=True)
    rows = []
    for key, (media, fallback, use) in ICONS.items():
        with open(os.path.join(d, media + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(svg(key, media))
        with open(os.path.join(d, dark(media) + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(svg(key, dark(media), NIGHT))
        rows.append("| `%s.svg` | `%s.svg` | %s (%s) |" % (media, dark(media), key, use))
    with open(os.path.join(d, "NOTICE.md"), "w", encoding="utf-8") as fh:
        fh.write(NOTICE % (2 * len(ICONS), "\n".join(rows)))

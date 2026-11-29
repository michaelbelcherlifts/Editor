"""Shared page setup for animation templates: the design stage and the caption safe zone."""

from __future__ import annotations

from .edl import EditError

FONT = "'Inter','SF Pro Display','Helvetica Neue','Segoe UI',Arial,sans-serif"
HEAVY = "'Inter Display','Inter','Arial Black','Segoe UI Black','Helvetica Neue',Arial,sans-serif"

# Named font choices, each a stack of fonts that ship with macOS or Windows so one of them is there.
FONTS = {
    "inter": FONT,
    "helvetica": "'Helvetica Neue',Helvetica,Arial,sans-serif",
    "impact": "Impact,Haettenschweiler,'Arial Narrow Bold','Arial Black',sans-serif",
    "condensed": "'Avenir Next Condensed','Bahnschrift Condensed','Arial Narrow','Helvetica Neue',sans-serif",
    "rounded": "'SF Pro Rounded','Arial Rounded MT Bold','Nunito','Segoe UI',sans-serif",
    "serif": "Georgia,'Times New Roman',Times,serif",
    "mono": "'JetBrains Mono','SF Mono',Menlo,Consolas,'Courier New',monospace",
}


# Fonts that ship inside the editor (SIL Open Font License, see fonts/OFL-*.txt), so a page looks the same
# on any computer. Inter is named by many templates but is rarely installed; without it pages fell back to
# Arial Black, which is much of what made captions look auto-generated.
EMBEDDED = {"montserrat": ("Montserrat", "Montserrat.ttf"), "anton": ("Anton", "Anton.ttf"), "inter": ("Inter", "Inter.ttf"),
            "bebas": ("Bebas Neue", "BebasNeue.ttf"), "pixel": ("Pixelify Sans", "PixelifySans.ttf"),
            "pressstart": ("Press Start 2P", "PressStart2P.ttf"),
            # round 49 (Michael: "make some of the fonts interchangeable"), in Instagram Edits' three families
            # (simple, bold, handwritten) plus condensed, serif and mono
            "poppins": ("Poppins", "Poppins.ttf"), "archivo": ("Archivo Black", "ArchivoBlack.ttf"),
            "caveat": ("Caveat", "Caveat.ttf"), "kalam": ("Kalam", "Kalam.ttf"),
            "oswald": ("Oswald", "Oswald.ttf"), "barlow": ("Barlow Condensed", "BarlowCondensed.ttf"),
            "dmserif": ("DM Serif Display", "DMSerifDisplay.ttf"), "spacemono": ("Space Mono", "SpaceMono.ttf"),
            # round 65: free look-alikes of the "top 5 cinematic fonts" Michael sent (DM reel #12): Times New
            # Roman, Sharpe, Vintage King, Brush Script; Milk And Honey's soft serif is closest to dmserif
            "instrument": ("Instrument Serif", "InstrumentSerif.ttf"),
            "instrumentitalic": ("Instrument Serif Italic", "InstrumentSerifItalic.ttf"),
            "playfair": ("Playfair Display Black", "PlayfairDisplayBlack.ttf"),
            "shrikhand": ("Shrikhand", "Shrikhand.ttf"), "greatvibes": ("Great Vibes", "GreatVibes.ttf")}

# The embedded fonts by kind, for picking one that suits a video (`stylebrain fonts`).
FONT_GROUPS = {
    "simple": ("inter", "poppins", "montserrat"),
    "bold": ("archivo", "montserrat", "anton"),
    "handwritten": ("caveat", "kalam", "greatvibes"),
    "condensed": ("oswald", "barlow", "bebas", "anton"),
    "serif": ("dmserif", "instrument", "instrumentitalic", "playfair"),
    "retro": ("shrikhand",),
    "mono": ("spacemono",),
    "pixel": ("pixel", "pressstart"),
}


def font_faces(*names: str) -> str:
    """@font-face rules (the font file inlined) for embedded fonts, by key (see EMBEDDED)."""
    import base64
    from pathlib import Path
    out = []
    for key in names:
        family, file = EMBEDDED[key]
        data = base64.b64encode((Path(__file__).parent / "fonts" / file).read_bytes()).decode()
        out.append(f"@font-face{{font-family:'{family}';src:url(data:font/ttf;base64,{data}) format('truetype');"
                   "font-weight:100 900;font-style:normal}")
    return "".join(out)


def font_stack(name: str) -> str:
    """The CSS font list for a named choice, or for any font installed on this computer by its exact name."""
    import re
    key = name.strip().lower()
    if key in EMBEDDED and key != "inter":
        return f"'{EMBEDDED[key][0]}',{FONT}"
    if key in FONTS:
        return FONTS[key]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 \-]{0,60}", name.strip()):
        raise EditError(f"font names use letters, numbers, spaces and hyphens; the named choices are {', '.join(FONTS)}")
    return f"'{name.strip()}',{FONT}"


def with_font(html: str, name: str | None) -> str:
    """The same page with every piece of text set in the chosen font."""
    if not name:
        return html
    key = name.strip().lower()
    faces = font_faces(key) if key in EMBEDDED else ""
    return html.replace("</style>", f"{faces}#stage,#stage *{{font-family:{font_stack(name)} !important}}</style>", 1)


# Running captions sit in this band of the frame (fractions of its height). Cards and
# panels keep out of it so they never cover the words being spoken.
CAPTION_BAND = (0.70, 0.92)
# On a vertical frame captions sit higher, above the apps' name and caption line (the caption
# slot in placement.py), and the top 8% is under the apps' top bar.
VERTICAL_CAPTION_BAND = (0.56, 0.80)


def _stage(width: int, height: int) -> tuple[float, float, float]:
    """Templates are designed for a frame whose short side is 1080. Returns the
    design-space width and height, and the scale that maps it onto the real frame."""
    scale = min(width, height) / 1080
    return width / scale, height / scale, scale


def _page(body: str, css: str, width: int = 1920, height: int = 1080, script: str = "") -> str:
    sw, sh, scale = _stage(width, height)
    js = f"<script>{script}</script>" if script else ""
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
            f"html,body{{margin:0;background:transparent;overflow:hidden}}"
            f"#stage{{width:{sw:.2f}px;height:{sh:.2f}px;zoom:{scale:.5f};position:relative;"
            f"overflow:hidden;font-family:{FONT};font-variant-ligatures:none}}"
            f"{css}</style></head><body><div id='stage'>{body}</div>{js}</body></html>")


def keep_clear_box(height_px: float, want: float, keep_clear, margin: float = 0.04,
                   width_px: float | None = None) -> tuple[float, float]:
    """Top and height (design pixels) for a centred card that stays above `keep_clear`.

    keep_clear is a [top, bottom] band as fractions of the frame height (the caption
    zone by default), or None to centre the card with no limit. The card shrinks to fit.
    Given width_px, a vertical frame with the default band uses the vertical caption band and
    keeps the card below the apps' top bar.
    """
    if width_px and height_px > width_px and keep_clear is CAPTION_BAND:
        keep_clear, margin = VERTICAL_CAPTION_BAND, max(margin, 0.09)
    if keep_clear is None:
        h = min(want, height_px * (1 - 2 * margin))
        return (height_px - h) / 2, h
    if len(keep_clear) != 2 or not 0 <= keep_clear[0] < keep_clear[1] <= 1:
        raise EditError("keep_clear is [top, bottom] as fractions of the frame height")
    top_room = keep_clear[0] - 0.02 - margin
    bottom_room = 1 - keep_clear[1] - 0.02 - margin
    if top_room >= bottom_room:   # card goes above the band
        space_top, space = margin * height_px, top_room * height_px
    else:                         # band is high on the frame: card goes below it
        space_top, space = (keep_clear[1] + 0.02) * height_px, bottom_room * height_px
    h = min(want, space)
    return space_top + (space - h) / 2, h


def fonts_text() -> str:
    """The embedded fonts by kind, with the --set font= name for each."""
    lines = ["Every template takes --set font=NAME (an embedded font below, a named system choice, or any",
             "installed font's exact name). text_fx and caption_style also take --set family=...", ""]
    for group, keys in FONT_GROUPS.items():
        lines.append(f"{group:12} " + ", ".join(f"{k} ({EMBEDDED[k][0]})" for k in keys))
    lines.append(f"{'system':12} " + ", ".join(FONTS))
    return "\n".join(lines)


def font_sheet_page(text: str = "Squat 600 lbs", width: int = 1080) -> tuple[str, int]:
    """A page with `text` set in every embedded font, grouped by kind. Returns the page and its height."""
    from html import escape
    rows, css, y = [], [], 40
    keys = [k for g in FONT_GROUPS.values() for k in g]
    seen = []
    for k in keys:
        if k not in seen:
            seen.append(k)
    for k in seen:
        group = next(g for g, ks in FONT_GROUPS.items() if k in ks)
        rows.append(f"<div class='r' style='top:{y}px'><span class='l'>{escape(group)} &middot; {k}</span>"
                    f"<span class='s' style=\"font-family:'{EMBEDDED[k][0]}'\">{escape(text)}</span></div>")
        y += 150
    css = (font_faces(*seen) + ".r{position:absolute;left:40px;right:40px;height:140px;border-bottom:1px solid #333}"
           ".l{display:block;font:600 22px/1.2 Arial,sans-serif;color:#9a9aa6}.s{display:block;font-size:76px;font-weight:700;"
           "line-height:1.15;color:#fff;white-space:nowrap;overflow:hidden}")
    page = (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>html,body{{margin:0;background:#111}}"
            f"body{{width:{width}px;height:{y + 20}px;position:relative;font-variant-ligatures:none}}{css}</style></head>"
            f"<body>{''.join(rows)}</body></html>")
    return page, y + 20

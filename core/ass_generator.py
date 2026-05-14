# from pathlib import Path

# FONT_NAME = "Roche Sans Light"
# FALLBACK_FONT_NAME = "Noto Sans"
# FONT_SIZE = 50
# FONT_SPACING = 0
# FONT_SCALE_X = 100
# FONT_SCALE_Y = 100
# PRIMARY_COLOUR = "&H00FFFFFF"
# OUTLINE_COLOUR = "&H00000000"
# BACKGROUND_COLOR = "black"
# # BACKGROUND_OPACITY = "90%"
# # ASS color format is &HAABBGGRR. 1A is roughly 10% transparent,
# # which gives a black subtitle box at roughly 90% opacity.
# BACK_COLOUR = "&HE6000000"
# BACKGROUND_PADDING = 15
# ALIGNMENT = 2
# MARGIN_L = 80
# MARGIN_R = 80
# MARGIN_V = 30

# FONT_SEARCH_DIRS = [
#     Path("/System/Library/Fonts"),
#     Path("/System/Library/Fonts/Supplemental"),
#     Path("/Library/Fonts"),
#     Path.home() / "Library/Fonts",
# ]


# def _font_is_installed(font_name):
#     normalized_font = "".join(ch for ch in font_name.lower() if ch.isalnum())

#     for font_dir in FONT_SEARCH_DIRS:
#         if not font_dir.exists():
#             continue

#         for font_path in font_dir.rglob("*"):
#             if font_path.suffix.lower() not in {".ttf", ".otf", ".ttc"}:
#                 continue

#             normalized_file = "".join(ch for ch in font_path.stem.lower() if ch.isalnum())
#             if normalized_font in normalized_file:
#                 return True

#     return False

# def resolve_font_name():
#     if _font_is_installed(FONT_NAME):
#         return FONT_NAME
#     return FALLBACK_FONT_NAME

# def _escape_ass_text(text):
#     return (
#         str(text)
#         .replace("\\", "\\\\")
#         .replace("{", "\\{")
#         .replace("}", "\\}")
#         .replace("\n", "\\N")
#     )

# def generate_ass(subtitles):
#     font_name = resolve_font_name()

#     ass = f"""[Script Info]
# ScriptType: v4.00+
# PlayResX: 1920
# PlayResY: 1080

# [V4+ Styles]
# Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding

# Style: Default,{font_name},{FONT_SIZE},{PRIMARY_COLOUR},&H000000FF,{OUTLINE_COLOUR},{BACK_COLOUR},0,0,0,0,{FONT_SCALE_X},{FONT_SCALE_Y},{FONT_SPACING},0,3,{BACKGROUND_PADDING},0,{ALIGNMENT},{MARGIN_L},{MARGIN_R},{MARGIN_V},1

# [Events]
# Format: Layer, Start, End, Style, Text
# """

#     for sub in subtitles:
#         start = convert_ass_time(sub["start"])
#         end = convert_ass_time(sub["end"])
#         text = _escape_ass_text(sub["text"])

#         ass += f"Dialogue: 0,{start},{end},Default,{text}\n"

#     return ass

# def convert_ass_time(srt_time):
#     return srt_time.replace(",", ".")[:-1]
from pathlib import Path
import unicodedata

# =============================================================================
# Style constants — edit these to change subtitle appearance globally
# =============================================================================

FONT_NAME     = "Roche Sans Light"
FALLBACK_FONT = "Noto Sans"
FONT_CHOICES = {"Roche Sans Light", "Noto Sans", "Arial", "Helvetica"}

FONT_SIZE     = 50          # spec: 50
FONT_SPACING  = 0            # no letter spacing
FONT_SCALE_X  = 100
FONT_SCALE_Y  = 100

PLAY_RES_X = 1920
PLAY_RES_Y = 1080

PRIMARY_COLOUR  = "&H00FFFFFF"   # white fill,  &H00BBGGRR  (00 = fully opaque)

BOX_COLOUR      = "&H1A000000"   # black at roughly 90% opacity
OUTLINE_COLOUR  = BOX_COLOUR
BACK_COLOUR     = BOX_COLOUR

TEXT_BORDER_STYLE = 1
BOX_BORDER_STYLE = 1
BOX_CORNER_RADIUS = 12
BOX_PADDING_X = 0
BOX_PADDING_Y = 0

ALIGNMENT = 2    # 2 = bottom-centre  (numpad layout: 1=BL 2=BC 3=BR …)

# MarginV = 30 → subtitle sits 30px from the bottom edge
# Spec "Align & Transform: 0/-30" means X-offset 0, Y-offset -30 (upward)
MARGIN_L = 80
MARGIN_R = 80
MARGIN_V = 30
DEFAULT_SUBTITLE_X = 0.5
DEFAULT_SUBTITLE_Y = 1 - (MARGIN_V / PLAY_RES_Y)

MAX_TEXT_WIDTH = PLAY_RES_X - MARGIN_L - MARGIN_R
LINE_HEIGHT = int(FONT_SIZE * 1.04)
TEXT_WIDTH_GUARD = 0

# =============================================================================
# Font resolution
# =============================================================================

FONT_SEARCH_DIRS = [
    Path("/System/Library/Fonts"),
    Path("/System/Library/Fonts/Supplemental"),
    Path("/Library/Fonts"),
    Path.home() / "Library/Fonts",
    # Windows paths (no-op on macOS)
    Path("C:/Windows/Fonts"),
    Path("C:/Users") / Path.home().name / "AppData/Local/Microsoft/Windows/Fonts",
]


def _font_is_installed(font_name: str) -> bool:
    normalised = "".join(ch for ch in font_name.lower() if ch.isalnum())
    for directory in FONT_SEARCH_DIRS:
        if not directory.exists():
            continue
        for font_path in directory.rglob("*"):
            if font_path.suffix.lower() not in {".ttf", ".otf", ".ttc"}:
                continue
            stem = "".join(ch for ch in font_path.stem.lower() if ch.isalnum())
            if normalised in stem:
                return True
    return False


def resolve_font(font_name: str | None = None) -> str:
    requested_font = font_name if font_name in FONT_CHOICES else FONT_NAME
    if _font_is_installed(requested_font):
        return requested_font
    return FALLBACK_FONT


# =============================================================================
# Time conversion
# =============================================================================

def _srt_to_ass_time(srt_time: str) -> str:
    """
    Convert SRT timestamp  HH:MM:SS,mmm  →  ASS timestamp  H:MM:SS.cc

    ASS uses centiseconds (2 digits) and a single-digit hour (0–9).
    e.g.  "00:00:10,120"  →  "0:00:10.12"
          "01:23:45,678"  →  "1:23:45.67"
    """
    # Replace comma with dot  →  "HH:MM:SS.mmm"
    ts = srt_time.strip().replace(",", ".")
    # Drop the last millisecond digit to get centiseconds  →  "HH:MM:SS.cc"
    ts = ts[:-1]
    # Strip the leading hour zero  "00:" → "0:"  (ASS = single-digit hours)
    if ts.startswith("0") and len(ts) > 1 and ts[1] != ":":
        pass   # multi-digit hour > 9 would start with "1" etc — keep as-is
    # Normalise hours to single digit: "00:…" → "0:…"
    parts = ts.split(":", 1)
    hour = str(int(parts[0]))   # "00" → "0",  "01" → "1",  "10" → "10"
    return f"{hour}:{parts[1]}"


# =============================================================================
# Text escaping
# =============================================================================

def _escape(text: str) -> str:
    """Escape special ASS characters and convert newlines to \\N."""
    return (
        str(text)
        .replace("\\", "\\\\")
        .replace("{",  "\\{")
        .replace("}",  "\\}")
        .replace("\n", "\\N")
    )


# =============================================================================
# ASS generation
# =============================================================================

_SCRIPT_INFO = """\
[Script Info]
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
WrapStyle: 0
ScaledBorderAndShadow: yes
"""

# Full V4+ Style format — all 23 fields required by the spec.
# Missing fields cause silent rendering differences across players.
_STYLE_FORMAT = (
    "Format: Name, Fontname, Fontsize, "
    "PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
    "Bold, Italic, Underline, StrikeOut, "
    "ScaleX, ScaleY, Spacing, Angle, "
    "BorderStyle, Outline, Shadow, "
    "Alignment, MarginL, MarginR, MarginV, Encoding"
)

# Full Events format — all 10 fields required.
# The Name, MarginL/R/V, Effect fields are often omitted in naive generators
# which causes layout issues in strict renderers (mpv, libass).
_EVENTS_FORMAT = (
    "Format: Layer, Start, End, Style, Name, "
    "MarginL, MarginR, MarginV, Effect, Text"
)


def _style_line(
    name: str,
    font: str,
    font_size: int,
    primary_colour: str,
    secondary_colour: str,
    outline_colour: str,
    back_colour: str,
    border_style: int,
    outline: int,
    shadow: int,
    alignment: int,
    spacing: int,
) -> str:
    return (
        f"Style: {name},"
        f"{font},{font_size},"
        f"{primary_colour},{secondary_colour},{outline_colour},{back_colour},"
        f"0,0,0,0,"
        f"{FONT_SCALE_X},{FONT_SCALE_Y},"
        f"{spacing},0,"
        f"{border_style},{outline},{shadow},"
        f"{alignment},{MARGIN_L},{MARGIN_R},{MARGIN_V},1"
    )


def _char_width_factor(ch: str) -> float:
    if ch.isspace():
        return 0.32
    if unicodedata.combining(ch):
        return 0.0

    category = unicodedata.category(ch)
    if category.startswith("P"):
        return 0.28
    if category.startswith("N"):
        return 0.52

    east_asian = unicodedata.east_asian_width(ch)
    if east_asian in {"W", "F"}:
        return 1.0

    name = unicodedata.name(ch, "")
    if "HEBREW" in name or "ARABIC" in name:
        return 0.42
    if category.startswith("L"):
        return 0.52
    return 0.5


def _estimate_text_width(text: str, font_size: int) -> int:
    return int(sum(_char_width_factor(ch) for ch in text) * font_size + TEXT_WIDTH_GUARD)


def _wrap_plain_line(line: str, max_width: int, font_size: int) -> list[str]:
    words = line.split()
    if not words:
        return [""]

    lines: list[str] = []
    current = words[0]

    for word in words[1:]:
        candidate = f"{current} {word}"
        if _estimate_text_width(candidate, font_size) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word

    lines.append(current)
    return lines


def _wrap_text(text: str, max_line_width: int, font_size: int) -> list[str]:
    wrapped: list[str] = []
    for raw_line in str(text).splitlines() or [""]:
        wrapped.extend(_wrap_plain_line(raw_line, max_line_width, font_size))
    return wrapped


def _rounded_rect_path(width: int, height: int, radius: int) -> str:
    r = max(0, min(radius, width // 2, height // 2))
    c = int(r * 0.55228475)
    w = width
    h = height

    return (
        f"m {r} 0 "
        f"l {w - r} 0 "
        f"b {w - r + c} 0 {w} {r - c} {w} {r} "
        f"l {w} {h - r} "
        f"b {w} {h - r + c} {w - r + c} {h} {w - r} {h} "
        f"l {r} {h} "
        f"b {r - c} {h} 0 {h - r + c} 0 {h - r} "
        f"l 0 {r} "
        f"b 0 {r - c} {r - c} 0 {r} 0"
    )


def _normalised_position(style_options: dict | None) -> tuple[float, float]:
    style_options = style_options or {}

    try:
        subtitle_x = float(style_options.get("subtitle_x", DEFAULT_SUBTITLE_X))
        subtitle_y = float(style_options.get("subtitle_y", DEFAULT_SUBTITLE_Y))
    except (TypeError, ValueError):
        subtitle_x = DEFAULT_SUBTITLE_X
        subtitle_y = DEFAULT_SUBTITLE_Y

    subtitle_x = min(1.0, max(0.0, subtitle_x))
    subtitle_y = min(1.0, max(0.0, subtitle_y))
    return subtitle_x, subtitle_y


def _style_value(style_options: dict | None, key: str, default, minimum=None, maximum=None):
    style_options = style_options or {}
    value = style_options.get(key, default)

    if isinstance(default, int):
        try:
            value = int(float(value))
        except (TypeError, ValueError):
            value = default
        if minimum is not None:
            value = max(minimum, value)
        if maximum is not None:
            value = min(maximum, value)

    return value


def _hex_to_ass_colour(hex_colour: str, opacity_percent: int) -> str:
    colour = str(hex_colour).strip().lstrip("#")
    if len(colour) != 6:
        colour = "000000"

    red = colour[0:2]
    green = colour[2:4]
    blue = colour[4:6]
    alpha = round((100 - opacity_percent) / 100 * 255)
    return f"&H{alpha:02X}{blue}{green}{red}".upper()


def generate_ass(subtitles: list[dict], style_options: dict | None = None) -> str:
    """
    Generate a complete .ass file string from a list of subtitle dicts.

    Each dict must have:  start (SRT timestamp), end (SRT timestamp), text (str)
    """
    font = resolve_font((style_options or {}).get("font_family"))
    subtitle_x, subtitle_y = _normalised_position(style_options)
    font_size = _style_value(style_options, "font_size", FONT_SIZE, 24, 96)
    box_padding_x = _style_value(style_options, "box_padding_x", BOX_PADDING_X, 0, 40)
    box_padding_y = _style_value(style_options, "box_padding_y", BOX_PADDING_Y, 0, 40)
    corner_radius = _style_value(style_options, "corner_radius", BOX_CORNER_RADIUS, 0, 32)
    box_opacity = _style_value(style_options, "box_opacity", 90, 0, 100)
    box_colour = _hex_to_ass_colour((style_options or {}).get("box_color", "#000000"), box_opacity)
    line_height = int(font_size * 1.04)
    max_line_width = max(1, MAX_TEXT_WIDTH - (2 * box_padding_x))

    text_style = _style_line(
        "Default",
        font,
        font_size,
        PRIMARY_COLOUR,
        "&H000000FF",
        "&H00000000",
        "&H00000000",
        TEXT_BORDER_STYLE,
        0,
        0,
        ALIGNMENT,
        FONT_SPACING,
    )
    box_style = _style_line(
        "RoundedBox",
        font,
        1,
        box_colour,
        box_colour,
        box_colour,
        box_colour,
        BOX_BORDER_STYLE,
        0,
        0,
        7,
        FONT_SPACING,
    )

    lines = [
        _SCRIPT_INFO.format(play_res_x=PLAY_RES_X, play_res_y=PLAY_RES_Y),
        "[V4+ Styles]",
        _STYLE_FORMAT,
        text_style,
        box_style,
        "",
        "[Events]",
        _EVENTS_FORMAT,
    ]

    for sub in subtitles:
        start = _srt_to_ass_time(sub["start"])
        end   = _srt_to_ass_time(sub["end"])
        text_lines = _wrap_text(sub["text"], max_line_width, font_size)
        text = _escape("\n".join(text_lines))
        line_count = max(1, len(text_lines))
        text_width = max((_estimate_text_width(line, font_size) for line in text_lines), default=0)
        box_width = min(MAX_TEXT_WIDTH, max(1, text_width + (2 * box_padding_x)))
        box_height = (line_count * line_height) + (2 * box_padding_y)
        text_x = int(subtitle_x * PLAY_RES_X)
        text_y = int(subtitle_y * PLAY_RES_Y)
        text_x = min(PLAY_RES_X - (box_width // 2), max(box_width // 2, text_x))
        text_y = min(PLAY_RES_Y - box_padding_y, max(box_height - box_padding_y, text_y))
        box_x = text_x - (box_width // 2)
        box_y = text_y - box_height + box_padding_y
        box_path = _rounded_rect_path(box_width, box_height, corner_radius)

        # Dialogue fields: Layer, Start, End, Style, Name, ML, MR, MV, Effect, Text
        lines.append(
            f"Dialogue: 0,{start},{end},RoundedBox,,0,0,0,,"
            f"{{\\pos({box_x},{box_y})\\p1}}{box_path}{{\\p0}}"
        )
        lines.append(
            f"Dialogue: 1,{start},{end},Default,,0,0,0,,"
            f"{{\\an2\\pos({text_x},{text_y})}}{text}"
        )

    return "\n".join(lines) + "\n"

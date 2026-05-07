import re
from docx import Document
from utils.convert_time import convert_time_format


# =============================================================================
# Shared helpers
# =============================================================================

_SKIP_VALUES = {"delete this", ""}

def _should_skip(text: str) -> bool:
    return str(text).strip().lower() in _SKIP_VALUES

def _clean(text: str) -> str:
    """Strip RTL/Unicode control chars that Word embeds in bidirectional text."""
    return text.replace("\u200f", "").replace("\u200e", "").strip()

def _seconds_to_srt(seconds: float) -> str:
    """Float seconds → SRT timestamp  HH:MM:SS,mmm"""
    hrs    = int(seconds // 3600)
    mins   = int((seconds % 3600) // 60)
    secs   = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    return f"{hrs:02}:{mins:02}:{secs:02},{millis:03}"

def _mm_ss_to_seconds(time_str: str) -> float:
    """'MM:SS' or 'HH:MM:SS' string → float seconds."""
    parts = time_str.strip().split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    elif len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    raise ValueError(f"Unrecognised time string: {time_str!r}")


# =============================================================================
# Timestamp normalisation
# =============================================================================
# Formats seen across all doc types:
#   MM:SS           →  "00:07"
#   HH:MM:SS        →  "00:00:07"
#   HH:MM:SS:CC     →  "00:00:07:15"   (CC = centiseconds, via convert_time_format)
#   HH:MM:SS,mmm    →  "00:00:07,150"  (already SRT — pass through)
# All normalised to "HH:MM:SS,mmm".

def _normalize_timestamp(s: str) -> str:
    s = s.strip()
    parts = s.split(":")
    if len(parts) == 4 and "," not in s:
        return convert_time_format(s)          # HH:MM:SS:CC → HH:MM:SS,mmm
    if len(parts) == 3:
        return s if "," in s else s + ",000"   # already SRT, or add millis
    if len(parts) == 2:
        mm, ss = parts
        return f"00:{int(mm):02}:{int(ss):02},000"
    raise ValueError(f"Cannot normalise timestamp: {s!r}")


# =============================================================================
# Format detection
# =============================================================================
# Regex matches ONE well-formed timecode only.
# Does NOT match concatenated codes like "00:00:10:1200:00:13:04".

_TS_RE = re.compile(r"^\d{1,2}(:\d{2}){1,3}(,\d{1,3})?$")

def _is_ts(s: str) -> bool:
    return bool(_TS_RE.match(s.strip()))

def _first_data_row(table) -> list[str]:
    """
    Return the first row that contains at least one timecode cell.
    This skips pure header rows like ["Sr. No.", "Start Time", "End Time", "Text"]
    whose cells are all plain text and would fool the format detector.
    Falls back to the first non-empty row if no timecode row is found.
    """
    first_nonempty = []
    for row in table.rows:
        cells = [c.text.strip() for c in row.cells]
        if not any(cells):
            continue
        if not first_nonempty:
            first_nonempty = cells
        # Use this row as soon as any cell looks like a real timestamp
        if any(_is_ts(c) for c in cells):
            return cells
    return first_nonempty

def _detect_format(table) -> str:
    """
    Inspect the first data row and return a format key.

    Standard formats  (start and end in SEPARATE columns)
    -------------------------------------------------------
    "std_3col"     →  start | end | text
    "std_4col_A"   →  srno  | start | end | text
    "std_4col_B"   →  start | end   | source | translation
    "std_5col"     →  srno  | start | end   | source | translation

    Legacy formats  (time combined / inferred)
    -------------------------------------------
    "leg_2col"     →  time_combined | text
    "leg_3col"     →  time(MM:SS or "tc,tc") | source | translation
    "leg_4col"     →  ID | time_concatenated | source | translation
    """
    row = _first_data_row(table)
    if not row:
        return "unknown"

    n = len(row)

    if n == 2:
        return "leg_2col"

    if n == 3:
        # Standard if the first TWO cells are both individual timestamps
        if _is_ts(row[0]) and _is_ts(row[1]):
            return "std_3col"
        return "leg_3col"

    if n == 4:
        if _is_ts(row[0]) and _is_ts(row[1]):
            # start | end | source | translation
            return "std_4col_B"
        if not _is_ts(row[0]) and _is_ts(row[1]) and _is_ts(row[2]):
            # srno | start | end | text
            return "std_4col_A"
        # ID | combined_time | source | translation  (legacy)
        return "leg_4col"

    if n == 5:
        # srno | start | end | source | translation
        return "std_5col"

    return "unknown"


# =============================================================================
# Text column detection  (replaces hardcoded translation column indices)
# =============================================================================
#
# Priority order:
#   1. Header keyword matching  — fast, zero deps, works when headers exist
#   2. langdetect on content    — works without headers; needs `pip install langdetect`
#   3. Last-column fallback     — always last resort
#
# The function returns the index of the column most likely to be the
# target/translation column, given a list of candidate column indices.
# =============================================================================

# -- 1. Header keywords -------------------------------------------------------

_TARGET_KEYWORDS = {
    "translation", "translated", "target", "subtitle", "subtitles",
    "output", "localized", "localised", "foreign", "dubbed",
    # common abbreviations
    "tl", "trg", "tgt",
}
_SOURCE_KEYWORDS = {
    "source", "original", "english", "input", "script",
    "src", "orig", "en",
}

def _find_header_row(table) -> list[str] | None:
    """
    Return the first row whose cells are all non-timecode text (i.e. a header),
    or None if the table has no header row.
    """
    for row in table.rows:
        cells = [c.text.strip() for c in row.cells]
        if not any(cells):
            continue
        # A header row has NO timecode cells
        if not any(_is_ts(c) for c in cells):
            return [c.lower() for c in cells]
        break   # first timecode row means no header
    return None


def _pick_col_by_header(header: list[str], candidates: list[int]) -> int | None:
    """
    Score each candidate column by its header keyword.
    Returns the index of the best target-language column, or None if ambiguous.
    """
    scores = {}   # col_index → score  (+1 target keyword, -1 source keyword)
    for idx in candidates:
        if idx >= len(header):
            continue
        cell = header[idx]
        score = 0
        for kw in _TARGET_KEYWORDS:
            if kw in cell:
                score += 1
        for kw in _SOURCE_KEYWORDS:
            if kw in cell:
                score -= 1
        scores[idx] = score

    if not scores:
        return None

    best_score = max(scores.values())
    best_cols  = [i for i, s in scores.items() if s == best_score]

    # Unambiguous match only — if tied, fall through to langdetect
    if len(best_cols) == 1 and best_score > 0:
        return best_cols[0]
    return None


# -- 2. Language detection ----------------------------------------------------

def _sample_column(table, col_idx: int, n: int = 8) -> list[str]:
    """Collect up to n non-empty, non-skippable cell texts from a column."""
    samples = []
    for row in table.rows:
        cells = [c.text.strip() for c in row.cells]
        if col_idx >= len(cells):
            continue
        text = cells[col_idx]
        if not _should_skip(text) and not _is_ts(text) and len(text) > 5:
            samples.append(text)
        if len(samples) >= n:
            break
    return samples


def _detect_lang(texts: list[str]) -> str | None:
    """Detect the dominant language from a list of text samples."""
    try:
        from langdetect import detect, LangDetectException
        from collections import Counter
        langs = []
        for t in texts:
            try:
                langs.append(detect(t))
            except LangDetectException:
                pass
        if langs:
            return Counter(langs).most_common(1)[0][0]
    except ImportError:
        pass   # langdetect not installed — silently skip
    return None


def _pick_col_by_language(table, candidates: list[int],
                          source_lang: str = "en") -> int | None:
    """
    Detect the language of each candidate column.
    Returns the column whose language differs most from source_lang.
    Falls back to None if langdetect is unavailable or ambiguous.
    """
    col_langs = {}
    for idx in candidates:
        samples = _sample_column(table, idx)
        lang = _detect_lang(samples)
        if lang:
            col_langs[idx] = lang

    if not col_langs:
        return None

    # Prefer column(s) that are NOT the source language
    non_source = [i for i, l in col_langs.items() if l != source_lang]
    if len(non_source) == 1:
        return non_source[0]

    # If multiple non-source columns (both are foreign) → pick last one
    # (translation convention: rightmost = final output)
    if non_source:
        return max(non_source)

    return None


# -- 3. Public resolver -------------------------------------------------------

def resolve_text_col(table, candidates: list[int],
                     source_lang: str = "en") -> int:
    """
    Given a table and a list of candidate column indices that might hold
    subtitle text, return the index of the translation/target column.

    Detection order
    ---------------
    1. Header keyword matching
    2. langdetect on sampled content
    3. Last candidate (rightmost column — universal localisation convention)

    Parameters
    ----------
    table        : docx table object
    candidates   : column indices that could be text  e.g. [2, 3]
    source_lang  : BCP-47 language code of the source ("en", "he", etc.)
                   used as the "not this one" signal for langdetect
    """
    if len(candidates) == 1:
        return candidates[0]   # no ambiguity

    # 1 — header keywords
    header = _find_header_row(table)
    if header:
        col = _pick_col_by_header(header, candidates)
        if col is not None:
            print(f"  🔍 Text column detected via header keyword → col {col} "
                  f"('{header[col]}')")
            return col

    # 2 — language detection
    col = _pick_col_by_language(table, candidates, source_lang)
    if col is not None:
        print(f"  🔍 Text column detected via language detection → col {col}")
        return col

    # 3 — fallback: rightmost candidate
    col = max(candidates)
    print(f"  🔍 Text column: fallback to rightmost → col {col}")
    return col


# =============================================================================
# Standard format parser  (one function handles all standard variants)
# =============================================================================

def _parse_standard(table, start_col: int, end_col: int,
                    text_col: int, source_col: int | None = None) -> list[dict]:
    """
    Generic parser for any format where start and end are in separate columns.

    start_col   index of the start-time column
    end_col     index of the end-time column
    text_col    hint for the preferred text column — overridden by resolve_text_col
    source_col  index of the fallback text column (source, optional)
    """
    # Auto-detect which text column is the translation
    candidates = ([source_col, text_col] if source_col is not None
                  else [text_col])
    text_col = resolve_text_col(table, candidates)
    # source_col = whichever candidate wasn't picked (for fallback)
    fallback_col = next((c for c in candidates if c != text_col), None)

    subtitles = []
    needed = max(start_col, end_col, text_col,
                 fallback_col if fallback_col is not None else 0)

    for row in table.rows:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) <= needed:
            continue

        trans = cells[text_col]
        if fallback_col is not None:
            text = trans if not _should_skip(trans) else cells[fallback_col]
        else:
            text = trans

        if _should_skip(text):
            continue

        try:
            start_srt = _normalize_timestamp(cells[start_col])
            end_srt   = _normalize_timestamp(cells[end_col])
        except (ValueError, TypeError):
            # silently skips header rows and malformed cells
            continue

        subtitles.append({
            "start": start_srt,
            "end":   end_srt,
            "text":  _clean(text),
        })

    return subtitles


# =============================================================================
# Legacy format parsers
# =============================================================================

# ---------------------------------------------------------------------------
# leg_2col:  time_combined("HH:MM:SS:CC, HH:MM:SS:CC") | text
# ---------------------------------------------------------------------------

def _parse_leg_2col(table) -> list[dict]:
    subtitles = []
    for row in table.rows:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) < 2:
            continue
        time_str, text = cells[0], cells[1]
        if _should_skip(text):
            continue
        parts = [p.strip() for p in time_str.split(",")]
        if len(parts) != 2:
            print(f"  ⚠️  Skipping row — expected 2 timecodes, got: {time_str!r}")
            continue
        try:
            start_srt = convert_time_format(parts[0])
            end_srt   = convert_time_format(parts[1])
        except (ValueError, TypeError) as exc:
            print(f"  ⚠️  Skipping row — bad timecode ({exc})")
            continue
        subtitles.append({"start": start_srt, "end": end_srt, "text": _clean(text)})
    return subtitles


# ---------------------------------------------------------------------------
# leg_3col:  time(MM:SS  or  "HH:MM:SS:CC, HH:MM:SS:CC") | source | translation
# ---------------------------------------------------------------------------

def _has_comma_timecodes(table) -> bool:
    """True if the first non-empty time cell contains a comma."""
    for row in table.rows:
        cells = [c.text.strip() for c in row.cells]
        if cells and cells[0]:
            return "," in cells[0]
    return False

def _parse_leg_3col(table) -> list[dict]:
    # Flavour B — comma-separated pair of timecodes in col 0
    if _has_comma_timecodes(table):
        subtitles = []
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if len(cells) < 3:
                continue
            time_str, _src, trans = cells[0], cells[1], cells[2]
            if _should_skip(trans):
                continue
            parts = [p.strip() for p in time_str.split(",")]
            if len(parts) != 2:
                print(f"  ⚠️  Skipping row — expected 2 timecodes, got: {time_str!r}")
                continue
            try:
                start_srt = convert_time_format(parts[0])
                end_srt   = convert_time_format(parts[1])
            except (ValueError, TypeError) as exc:
                print(f"  ⚠️  Skipping row — bad timecode ({exc})")
                continue
            subtitles.append({"start": start_srt, "end": end_srt, "text": _clean(trans)})
        return subtitles

    # Flavour A — single MM:SS start; infer end from next row
    raw: list[tuple[float, str]] = []
    for row in table.rows:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) < 3:
            continue
        time_str, _src, trans = cells[0], cells[1], cells[2]
        if _should_skip(trans):
            continue
        try:
            raw.append((_mm_ss_to_seconds(time_str), trans))
        except (ValueError, TypeError):
            continue

    # Merge same-timestamp rows (disclaimer cards, bullet lists, etc.)
    merged: list[tuple[float, str]] = []
    for start_sec, text in raw:
        if merged and merged[-1][0] == start_sec:
            merged[-1] = (start_sec, merged[-1][1] + "\n" + text)
        else:
            merged.append((start_sec, text))

    multi = sum(1 for _, t in merged if "\n" in t)
    if multi:
        print(f"  ℹ️  Merged {multi} same-timestamp group(s) into single subtitle entries")

    subtitles = []
    for i, (start_sec, text) in enumerate(merged):
        end_sec = merged[i + 1][0] if i + 1 < len(merged) else start_sec + 3.0
        subtitles.append({
            "start": _seconds_to_srt(start_sec),
            "end":   _seconds_to_srt(end_sec),
            "text":  text,
        })
    return subtitles


# ---------------------------------------------------------------------------
# leg_4col:  ID | time_concatenated(22 chars) | source | translation
# ---------------------------------------------------------------------------

_TC_LEN = 11   # length of one "HH:MM:SS:CC" token

def _parse_leg_4col(table) -> list[dict]:
    # Detect translation column once before the loop
    text_col    = resolve_text_col(table, [2, 3])
    fallback_col = 3 if text_col == 2 else 2

    subtitles = []
    for row in table.rows:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) < 4:
            continue
        id_val, time_str = cells[0], cells[1]
        if id_val.lower() == "id":
            continue
        text = cells[text_col] if not _should_skip(cells[text_col]) else cells[fallback_col]
        if _should_skip(text):
            continue
        if len(time_str) != _TC_LEN * 2:
            print(f"  ⚠️  Skipping row {id_val!r} — unexpected timecode length: {time_str!r}")
            continue
        try:
            start_srt = convert_time_format(time_str[:_TC_LEN])
            end_srt   = convert_time_format(time_str[_TC_LEN:])
        except (ValueError, TypeError) as exc:
            print(f"  ⚠️  Skipping row {id_val!r} — bad timecode ({exc})")
            continue
        subtitles.append({"start": start_srt, "end": end_srt, "text": _clean(text)})
    return subtitles


# =============================================================================
# Dispatch table  +  Public entry point
# =============================================================================

_FORMAT_LABEL = {
    "std_3col":   "3-col standard  (start | end | text)",
    "std_4col_A": "4-col standard  (srno | start | end | text)",
    "std_4col_B": "4-col standard  (start | end | source | translation)",
    "std_5col":   "5-col standard  (srno | start | end | source | translation)",
    "leg_2col":   "2-col legacy    (time_combined | text)",
    "leg_3col":   "3-col legacy    (time | source | translation)",
    "leg_4col":   "4-col legacy    (ID | time_concat | source | translation)",
}

def _dispatch(fmt: str, table) -> list[dict]:
    if fmt == "std_3col":
        return _parse_standard(table, start_col=0, end_col=1, text_col=2)
    if fmt == "std_4col_A":
        return _parse_standard(table, start_col=1, end_col=2, text_col=3)
    if fmt == "std_4col_B":
        return _parse_standard(table, start_col=0, end_col=1, text_col=3, source_col=2)
    if fmt == "std_5col":
        return _parse_standard(table, start_col=1, end_col=2, text_col=4, source_col=3)
    if fmt == "leg_2col":
        return _parse_leg_2col(table)
    if fmt == "leg_3col":
        return _parse_leg_3col(table)
    if fmt == "leg_4col":
        return _parse_leg_4col(table)
    return []


def parse_docx(file_path: str) -> list[dict]:
    """
    Parse a .docx subtitle/translation file into a list of subtitle dicts.

    Supported layouts
    -----------------
    Standard  (start & end in separate columns)
      3-col  →  start | end | text
      4-col  →  srno | start | end | text
      4-col  →  start | end | source | translation
      5-col  →  srno | start | end | source | translation

    Legacy  (time combined or inferred)
      2-col  →  "HH:MM:SS:CC, HH:MM:SS:CC" | text
      3-col  →  time(MM:SS or "tc,tc") | source | translation
      4-col  →  ID | time_concatenated | source | translation

    Timestamp formats accepted anywhere
      MM:SS  |  HH:MM:SS  |  HH:MM:SS:CC  |  HH:MM:SS,mmm

    Returns
    -------
    list of {"start": "HH:MM:SS,mmm", "end": "HH:MM:SS,mmm", "text": str}
    """
    print(f"📄 Parsing DOCX: {file_path}")
    doc = Document(file_path)
    all_subtitles = []

    for idx, table in enumerate(doc.tables):
        if not table.rows:
            continue

        fmt = _detect_format(table)

        if fmt == "unknown":
            n = len(_first_data_row(table))
            print(f"  ⚠️  Table {idx}: unrecognised layout ({n} cols) — skipped")
            continue

        parsed = _dispatch(fmt, table)
        print(f"  ✅ Table {idx}: {_FORMAT_LABEL[fmt]} → {len(parsed)} entries")
        all_subtitles.extend(parsed)

    print(f"📋 Total subtitle entries parsed: {len(all_subtitles)}")
    return all_subtitles

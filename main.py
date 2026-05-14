import os
import ssl
from core.video import burn_subtitles
from core.subtitles import generate_srt
from core.excel_parser import parse_excel
from core.doc_parser import parse_docx
from core.ass_generator import generate_ass

ssl._create_default_https_context = ssl._create_unverified_context


def parse_input(file_path: str) -> list[dict]:
    """
    Dispatch to the correct parser based on file extension.

    Supported inputs
    ----------------
    .xlsx / .xls  →  excel_parser.parse_excel
    .docx         →  doc_parser.parse_docx
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext in (".xlsx", ".xls"):
        return parse_excel(file_path)
    elif ext == ".docx":
        return parse_docx(file_path)
    else:
        raise ValueError(
            f"Unsupported input format '{ext}'. "
            "Expected .xlsx, .xls, or .docx"
        )


def main():
    # ── Paths ────────────────────────────────────────────────────────────────
    video_path  = "input3.mp4"
    # srt_path    = "subtitles.srt"
    final_video = "final.mp4"
    ass_path = "subtitles.ass"

    # 👇 Change this to any .xlsx or .docx file — the parser auto-detects
    input_file  = "translation_sample-2.docx"   # or e.g. "doc_file.docx"

    # ── Parse ────────────────────────────────────────────────────────────────
    subtitles = parse_input(input_file)

    # # ── Generate SRT ─────────────────────────────────────────────────────────
    # srt_content = generate_srt(subtitles)

    # with open(srt_path, "w", encoding="utf-8") as f:
    #     f.write(srt_content)
    # print(f"✅ SRT written → {srt_path}  ({len(subtitles)} entries)")
    ass_content = generate_ass(subtitles)

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass_content)

    print("ASS subtitle file created")

    # ── Burn subtitles ───────────────────────────────────────────────────────
    burn_subtitles(video_path, ass_path, final_video)

    # ── Debug preview ────────────────────────────────────────────────────────
    print(f"\nSubtitle count: {len(subtitles)}")
    print("First 3 entries:")
    for entry in subtitles[:3]:
        print(f"  {entry['start']} --> {entry['end']}  |  {entry['text'][:60]}")


if __name__ == "__main__":
    main()

# import subprocess
# from pathlib import Path

# PROJECT_ROOT = Path(__file__).resolve().parent.parent
# FFMPEG_PATH = PROJECT_ROOT / "ffmpeg"


# def _escape_filter_path(path: str) -> str:
#     """Escape a path for ffmpeg's filtergraph parser."""
#     abs_path = Path(path).resolve()

#     try:
#         filter_path = abs_path.relative_to(PROJECT_ROOT)
#     except ValueError:
#         filter_path = abs_path

#     escaped = str(filter_path).replace("\\", "/")
#     for char in ("\\", "'", ":", "[", "]", ",", ";", " "):
#         escaped = escaped.replace(char, f"\\{char}")
#     return escaped


# def burn_subtitles(video_path, subtitle_path, output):
#     print("🔥 Burning subtitles...")

#     subtitle_file = Path(subtitle_path)
#     if not subtitle_file.exists() or subtitle_file.stat().st_size == 0:
#         raise ValueError(f"Subtitle file is missing or empty: {subtitle_file.resolve()}")

#     output_file = Path(output)
#     output_file.parent.mkdir(parents=True, exist_ok=True)

#     ext = subtitle_file.suffix.lower()
#     if ext == ".ass":
#         subtitle_filter = "ass"
#     elif ext == ".srt":
#         subtitle_filter = "subtitles"
#     else:
#         raise ValueError(f"Unsupported subtitle format '{ext}'. Expected .srt or .ass")

#     command = [
#         str(FFMPEG_PATH),
#         "-y",
#         "-i", str(Path(video_path).resolve()),
#         "-vf", f"{subtitle_filter}={_escape_filter_path(subtitle_path)}",
#         str(output_file.resolve())
#     ]

#     try:
#         subprocess.run(command, check=True, capture_output=True, text=True)
#     except subprocess.CalledProcessError as error:
#         details = (error.stderr or error.stdout or str(error)).strip()
#         raise RuntimeError(f"ffmpeg failed while burning subtitles: {details}") from error

#     print("✅ Video with subtitles created successfully")
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FFMPEG_PATH = PROJECT_ROOT / "ffmpeg"

def _escape_filter_path(path: str) -> str:
    """Escape a path for ffmpeg filtergraph — handles spaces and special chars."""
    abs_path = Path(path).resolve()
    try:
        filter_path = abs_path.relative_to(PROJECT_ROOT)
    except ValueError:
        filter_path = abs_path

    escaped = str(filter_path).replace("\\", "/")
    for char in ("\\", "'", ":", "[", "]", ",", ";", " "):
        escaped = escaped.replace(char, f"\\{char}")
    return escaped


def burn_subtitles(video_path, subtitle_path, output):
    print("🔥 Burning subtitles...")

    subtitle_file = Path(subtitle_path)
    if not subtitle_file.exists() or subtitle_file.stat().st_size == 0:
        raise ValueError(f"Subtitle file is missing or empty: {subtitle_file.resolve()}")

    output_file = Path(output)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    ext = subtitle_file.suffix.lower()
    escaped_path = _escape_filter_path(subtitle_path)

    if ext == ".ass":
        vf = f"ass={escaped_path}"
    elif ext == ".srt":
        vf = f"subtitles={escaped_path}"
    else:
        raise ValueError(f"Unsupported subtitle format \'{ext}\'. Expected .srt or .ass")

    command = [
        str(FFMPEG_PATH), "-y",
        "-i", str(Path(video_path).resolve()),
        "-vf", vf,
        str(output_file.resolve())
    ]

    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as error:
        details = (error.stderr or error.stdout or str(error)).strip()
        raise RuntimeError(f"ffmpeg failed: {details}") from error

    print("✅ Video with subtitles created successfully")

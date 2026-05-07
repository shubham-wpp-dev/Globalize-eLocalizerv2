import pandas as pd

_SKIP_VALUES = {"delete this", ""}

def _should_skip(text) -> bool:
    return str(text).strip().lower() in _SKIP_VALUES

def parse_excel(file_path):
    print("📊 Parsing Excel file...")
    df = pd.read_excel(file_path)

    subtitles = []

    for i, row in df.iterrows():
        if _should_skip(row["Text"]):
            continue
        subtitles.append({
            "start": row["Start Time"],
            "end": row["End Time"],
            "text": row["Text"]
        })

    print("Excel parsing completed")
    print(subtitles)
    return subtitles
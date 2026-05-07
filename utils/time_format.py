# def format_time(seconds):
#     hrs = int(seconds // 3600)
#     mins = int((seconds % 3600) // 60)
#     secs = int(seconds % 60)
#     millis = int((seconds - int(seconds)) * 1000)

#     return f"{hrs:02}:{mins:02}:{secs:02},{millis:03}"

def format_time(value):
    # Case 1: Already correct format (00:00:03,000)
    if isinstance(value, str) and "," in value:
        return value

    # Case 2: String without milliseconds (00:00:03)
    if isinstance(value, str) and ":" in value:
        return value + ",000"

    # Case 3: Float seconds (Whisper)
    if isinstance(value, (int, float)):
        seconds = float(value)

        hrs = int(seconds // 3600)
        mins = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds - int(seconds)) * 1000)

        return f"{hrs:02}:{mins:02}:{secs:02},{millis:03}"

    # Fallback
    raise ValueError(f"Unsupported time format: {value}")
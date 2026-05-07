from utils.time_format import format_time

#Generate SRT
def generate_srt(segments):
    # lines = text.split(". ")
    srt = ""
    # time = 0
    for i, segment in enumerate(segments):
        start_time = format_time(segment["start"])
        end_time = format_time(segment["end"])
        text = segment["text"].strip()
        # time += 3
        # end_time = format_time(time)
        # srt += f"{i+1}\n{start_time} --> {end_time}\n{line.strip()}\n\n"
        srt += f"{i+1}\n{start_time} --> {end_time}\n{text}\n\n"
    return srt
import subprocess
import os

#Subtitle Burn
def burn_subtitles(video_path, srt_path, output):
    print("🔥 Burning subtitles...")
    abs_srt = os.path.abspath(srt_path)
    if not os.path.exists(abs_srt) or os.path.getsize(abs_srt) == 0:
        raise ValueError(f"Subtitle file is missing or empty: {abs_srt}")

    command = [
        "./ffmpeg",
        "-y",
        "-i", video_path,
        "-vf", f"subtitles={abs_srt}",
        output
    ]
    subprocess.run(command, check=True)
    print("Video with subtitles created successfully")
    

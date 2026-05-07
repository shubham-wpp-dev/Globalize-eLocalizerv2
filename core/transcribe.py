import whisper

model = whisper.load_model("base")

def transcribe_audio(audio_path):
    print("🧠 Transcribing with Whisper...")
    result = model.transcribe(audio_path)
    print("Transcription completed")
    return result["segments"]
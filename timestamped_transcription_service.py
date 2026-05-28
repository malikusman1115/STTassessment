import os
import assemblyai as aai

ALLOWED_EXT = [".wav", ".mp3", ".m4a", ".flac"]


class TimestampedTranscriptionService:
    """
    Validates an audio file, sends it to AssemblyAI, and returns
    transcription broken into segments with start/end timestamps.
    """

    def __init__(self, api_key):
        aai.settings.api_key = api_key
        self.transcriber = aai.Transcriber()

    def validate_file(self, file_path):
        if not os.path.exists(file_path):
            return False, "file not found"

        ext = os.path.splitext(file_path)[1].lower()

        if ext not in ALLOWED_EXT:
            return False, "invalid file only audio allowed"

        return True, "ok"

    def accept_audio(self, file_path):
        valid, msg = self.validate_file(file_path)

        if not valid:
            return {"status": "error", "message": msg}

        return {"status": "success", "file": file_path}

    def transcribe_audio_with_timestamps(self, file_path):
        try:
            config = aai.TranscriptionConfig()

            result = self.transcriber.transcribe(file_path, config=config)

            segments = []

            for u in result.utterances:
                segments.append({
                    "start": u.start,
                    "end": u.end,
                    "text": u.text
                })

            return {
                "status": "success",
                "segments": segments
            }

        except Exception as e:
            return {"status": "error", "message": str(e)}

    def run(self, file_path):
        accepted = self.accept_audio(file_path)

        if accepted["status"] != "success":
            return accepted

        return self.transcribe_audio_with_timestamps(file_path)


if __name__ == "__main__":
    API_KEY = "YOUR_ASSEMBLYAI_API_KEY"

    service = TimestampedTranscriptionService(API_KEY)

    print(service.run("test.mp3"))

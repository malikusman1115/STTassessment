import os
import assemblyai as aai

ALLOWED_EXT = [".wav", ".mp3", ".m4a", ".flac"]


class TranscriptionService:
    """
    Validates an audio file and transcribes it using the AssemblyAI API.
    Returns the full transcribed text as output.
    """

    def __init__(self, api_key):
        aai.settings.api_key = api_key
        self.transcriber = aai.Transcriber()

    def validate_audio(self, file_path):
        if not os.path.exists(file_path):
            return False, "file not found"

        ext = os.path.splitext(file_path)[1].lower()

        if ext not in ALLOWED_EXT:
            return False, "invalid file only audio allowed"

        return True, "ok"

    def transcribe(self, file_path):
        valid, msg = self.validate_audio(file_path)

        if not valid:
            return {"status": "error", "message": msg}

        try:
            result = self.transcriber.transcribe(file_path)

            return {
                "status": "success",
                "text": result.text
            }

        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }


if __name__ == "__main__":
    API_KEY = "YOUR_ASSEMBLYAI_API_KEY"

    pipeline = TranscriptionService(API_KEY)

    audio_file = "test.mp3"

    output = pipeline.transcribe(audio_file)

    print(output)

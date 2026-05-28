import os

ALLOWED_EXT = [".wav", ".mp3", ".m4a", ".flac"]


class AudioInputService:
    """
    A simple validation layer that checks if an audio file
    exists and has a supported extension before passing it
    to the transcription pipeline.
    """

    def validate_file(self, file_path):
        if not os.path.exists(file_path):
            return "file not found"

        ext = os.path.splitext(file_path)[1].lower()

        if ext not in ALLOWED_EXT:
            return "invalid file only audio allowed"

        return "valid audio file accepted"

    def accept_audio(self, file_path):
        check = self.validate_file(file_path)

        if check != "valid audio file accepted":
            return {"status": "error", "message": check}

        return {
            "status": "success",
            "message": "audio file accepted for processing",
            "file": file_path
        }


if __name__ == "__main__":
    service = AudioInputService()
    print(service.accept_audio("test.mp3"))

"""Optional voice questions: record from the microphone and turn speech into text, on this computer.

Needs the packages in requirements-voice.txt. If they are missing, AVAILABLE is False
and the app simply hides the microphone button.
"""
import threading

try:
    import numpy as np
    import sounddevice as sd
    from faster_whisper import WhisperModel
    AVAILABLE = True
    PROBLEM = ""
except Exception as error:  # not installed, or no microphone driver
    AVAILABLE = False
    PROBLEM = str(error)

RATE = 16000  # the speech model expects 16 kHz mono audio


class Voice:
    def __init__(self, model_size="base"):
        self.model_size = model_size
        self.model = None
        self.stream = None
        self.chunks = []
        self.lock = threading.Lock()

    def load(self):
        """Loads the speech model (downloads about 150 MB the first time). Runs on the processor."""
        if self.model is None:
            self.model = WhisperModel(self.model_size, device="cpu", compute_type="int8")

    def start(self):
        self.chunks = []

        def keep(data, frames, time, status):
            with self.lock:
                self.chunks.append(data.copy())
        self.stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32", callback=keep)
        self.stream.start()

    def stop(self):
        """Stops recording and returns the audio."""
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        with self.lock:
            if not self.chunks:
                return np.zeros(0, dtype="float32")
            return np.concatenate(self.chunks)[:, 0]

    def transcribe(self, audio):
        if len(audio) < RATE // 4:  # under a quarter of a second
            return ""
        self.load()
        segments, _info = self.model.transcribe(audio, beam_size=1, vad_filter=False)
        return " ".join(segment.text.strip() for segment in segments).strip()

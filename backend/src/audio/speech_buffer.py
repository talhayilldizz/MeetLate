import wave
from collections import deque
from dataclasses import dataclass
from io import BytesIO
from math import ceil
from src.engines.vad.silero_engine import SileroEngine


@dataclass
class SpeechSegment:
    pcm_bytes: bytes
    start_ms: int
    end_ms: int

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms

    def to_wav(self) -> bytes:
        buffer = BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(self.pcm_bytes)

        return buffer.getvalue()


class SpeechBuffer:
    FRAME_MS = 32
    SPEECH_THRESHOLD = 0.5
    SILENCE_THRESHOLD = 0.35
    MIN_SILENCE_MS = 500
    MIN_SPEECH_MS = 250
    MAX_SPEECH_MS = 10000
    PADDING_MS = 200

    def __init__(self):
        self._vad = SileroEngine()

        self._silence_limit = ceil(self.MIN_SILENCE_MS / self.FRAME_MS)
        self._speech_limit = ceil(self.MIN_SPEECH_MS / self.FRAME_MS)
        self._max_frames = (self.MAX_SPEECH_MS // self.FRAME_MS)
        self._padding_frames = ceil(self.PADDING_MS / self.FRAME_MS)

        self.reset()

    def reset(self):
        self._vad.reset()

        self._pre_roll = deque(maxlen=self._padding_frames)
        self._frames = []
        self._is_speaking = False
        self._silence_frames = 0
        self._speech_frames = 0
        self._start_ms = 0
        self._frame_index = 0

    @property
    def is_speaking(self) -> bool:
        return self._is_speaking

    def process_frame(
        self,
        pcm_bytes: bytes
    ) -> dict | None:
        probability = self._vad.predict(pcm_bytes)
        current_ms = self._frame_index * self.FRAME_MS
        self._frame_index += 1

        if not self._is_speaking:
            if probability >= self.SPEECH_THRESHOLD:
                self._is_speaking = True
                self._start_ms = (
                    current_ms
                    - len(self._pre_roll) * self.FRAME_MS
                )
                self._frames = list(self._pre_roll)
                self._frames.append(pcm_bytes)
                self._pre_roll.clear()
                self._speech_frames = 1
                self._silence_frames = 0

                return {
                    "type": "speech_start",
                    "start_ms": self._start_ms,
                    "probability": probability
                }

            self._pre_roll.append(pcm_bytes)
            return None

        self._frames.append(pcm_bytes)

        if probability >= self.SPEECH_THRESHOLD:

            self._speech_frames += 1
            self._silence_frames = 0

        elif probability < self.SILENCE_THRESHOLD:

            self._silence_frames += 1

        else:

            self._silence_frames = 0

        # Kullanıcı konuşmayı bitirdi
        if self._silence_frames >= self._silence_limit:

            return self._finish("silence")

        # Maksimum segment süresine ulaşıldı
        if len(self._frames) >= self._max_frames:

            return self._finish("max_duration")

        return None

    def _finish(self, reason: str) -> dict:

        frames = self._frames

        # Fazla sessizliği segmentten çıkar
        if reason == "silence":

            trim_count = max(
                0,
                self._silence_frames - self._padding_frames
            )

            if trim_count > 0:

                self._pre_roll.extend(
                    frames[-trim_count:]
                )

                frames = frames[:-trim_count]

        end_ms = (
            self._start_ms
            + len(frames) * self.FRAME_MS
        )

        if self._speech_frames < self._speech_limit:

            event = {
                "type": "speech_discarded",
                "reason": "too_short"
            }

        else:

            segment = SpeechSegment(
                pcm_bytes=b"".join(frames),
                start_ms=self._start_ms,
                end_ms=end_ms
            )

            event = {
                "type": "speech_end",
                "reason": reason,
                "segment": segment
            }

        self._frames = []
        self._is_speaking = False
        self._speech_frames = 0
        self._silence_frames = 0

        return event

    def flush(self) -> dict | None:

        if not self._is_speaking:

            return None

        return self._finish("stream_end")
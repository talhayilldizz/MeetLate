import numpy as np
from faster_whisper.vad import get_vad_model

class SileroEngine:
    SAMPLE_RATE = 16000
    FRAME_SIZE = 512
    FRAME_BYTES = 1024
    CONTEXT_SIZE = 64

    def __init__(self):
        self._session = get_vad_model().session
        self.reset()

    def reset(self) -> None:
        self._h = np.zeros(
            (1, 1, 128),
            dtype=np.float32
        )
        self._c = np.zeros(
            (1, 1, 128),
            dtype=np.float32
        )
        self._context = np.zeros(
            self.CONTEXT_SIZE,
            dtype=np.float32
        )

    def predict(self, pcm_bytes: bytes) -> float:
        if len(pcm_bytes) != self.FRAME_BYTES:
            raise ValueError(
                "Expected 1024 bytes of PCM16 audio"
            )

        audio = np.frombuffer(
            pcm_bytes,
            dtype="<i2"
        ).astype(np.float32)

        audio /= 32768.0

        model_input = np.concatenate(
            (self._context, audio)
        ).reshape(1, -1)

        probabilities, h, c = self._session.run(
            ["speech_probs", "hn", "cn"],
            {
                "input": model_input,
                "h": self._h,
                "c": self._c
            }
        )
        self._h = h
        self._c = c
        self._context = audio[
            -self.CONTEXT_SIZE:
        ].copy()

        return float(probabilities.item())
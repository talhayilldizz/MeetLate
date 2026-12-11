import io
import wave

import numpy as np
import sounddevice as sd
import soxr

from devices import AudioDevices


class Speaker:

    def __init__(
        self,
        device_id: int | None = None
    ):

        self._format = AudioDevices.get_format(
            device_id=device_id,
            kind="output"
        )

        self._device_id = (
            self._format["device_id"]
        )

        self._sample_rate = (
            self._format["sample_rate"]
        )

        self._channels = (
            self._format["channels"]
        )

        print(
            f"Speaker: {self._format['name']}"
        )

        print(
            f"Output format: "
            f"{self._sample_rate} Hz / "
            f"{self._channels} channel(s)"
        )

    def play(self, audio_bytes: bytes):

        with wave.open(
            io.BytesIO(audio_bytes),
            "rb"
        ) as wav:

            sample_rate = wav.getframerate()
            channels = wav.getnchannels()
            sample_width = wav.getsampwidth()

            if sample_width != 2:

                raise ValueError(
                    "Expected PCM 16-bit WAV"
                )

            frames = wav.readframes(
                wav.getnframes()
            )

        samples = np.frombuffer(
            frames,
            dtype="<i2"
        ).astype(np.float32)

        samples = samples.reshape(
            -1,
            channels
        )

        # Mono dönüşümü
        mono = samples.mean(axis=1)

        # Sample rate dönüşümü
        if sample_rate != self._sample_rate:

            mono = soxr.resample(
                mono,
                sample_rate,
                self._sample_rate,
                quality="MQ"
            )

        # Cihazın kanal sayısına dönüştür
        samples = np.repeat(
            mono[:, None],
            self._channels,
            axis=1
        )

        pcm = np.clip(
            np.rint(samples),
            -32768,
            32767
        ).astype("<i2")

        with sd.RawOutputStream(
            device=self._device_id,
            samplerate=self._sample_rate,
            channels=self._channels,
            dtype="int16",
            latency="low"
        ) as stream:

            stream.write(
                pcm.tobytes()
            )
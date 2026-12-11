import argparse

import numpy as np
import sounddevice as sd
import soxr

from devices import AudioDevices


class Microphone:

    SAMPLE_RATE = 16000
    CHANNELS = 1
    FRAME_SIZE = 512
    FRAME_BYTES = 1024

    def __init__(
        self,
        device_id: int | None = None
    ):

        self._device_id = device_id

        self._stream = None
        self._resampler = None

        self._input_sample_rate = None
        self._input_channels = None
        self._input_frame_size = None

        self._buffer = bytearray()

    def start(self):

        if self._stream is not None:
            return

        audio_format = AudioDevices.get_format(
            device_id=self._device_id,
            kind="input"
        )

        self._input_sample_rate = (
            audio_format["sample_rate"]
        )

        self._input_channels = (
            audio_format["channels"]
        )

        self._input_frame_size = round(
            self._input_sample_rate * 0.032
        )

        self._buffer.clear()

        self._resampler = None

        if self._input_sample_rate != self.SAMPLE_RATE:

            self._resampler = soxr.ResampleStream(
                self._input_sample_rate,
                self.SAMPLE_RATE,
                1,
                dtype="float32",
                quality="MQ"
            )

        self._stream = sd.RawInputStream(
            device=audio_format["device_id"],
            samplerate=self._input_sample_rate,
            channels=self._input_channels,
            dtype="int16",
            blocksize=self._input_frame_size,
            latency="low"
        )

        try:

            self._stream.start()

        except Exception:

            self._stream.close()
            self._stream = None

            raise

        print(
            f"Microphone: {audio_format['name']}"
        )

        print(
            f"Input format: "
            f"{self._input_sample_rate} Hz / "
            f"{self._input_channels} channel(s)"
        )

    def _read_and_convert(self):

        data, overflowed = self._stream.read(
            self._input_frame_size
        )

        if overflowed:

            print("Warning: Audio input overflow")

        samples = np.frombuffer(
            data,
            dtype="<i2"
        ).astype(np.float32)

        samples = samples.reshape(
            -1,
            self._input_channels
        )

        # Mono dönüşümü
        mono = samples.mean(axis=1)

        # Dinamik sample rate dönüşümü
        if self._resampler is not None:

            mono = self._resampler.resample_chunk(
                mono,
                last=False
            )

        pcm = np.clip(
            np.rint(mono),
            -32768,
            32767
        ).astype("<i2")

        self._buffer.extend(
            pcm.tobytes()
        )

    def read(self) -> bytes:

        if self._stream is None:

            raise RuntimeError(
                "Microphone is not started"
            )

        while len(self._buffer) < self.FRAME_BYTES:

            self._read_and_convert()

        frame = bytes(
            self._buffer[:self.FRAME_BYTES]
        )

        del self._buffer[:self.FRAME_BYTES]

        return frame

    def stop(self):

        if self._stream is not None:

            try:

                self._stream.stop()

            finally:

                self._stream.close()
                self._stream = None

        self._buffer.clear()
        self._resampler = None


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--device",
        type=int,
        default=None
    )

    args = parser.parse_args()

    microphone = Microphone(
        device_id=args.device
    )

    try:

        microphone.start()

        frame_count = 0

        while True:

            pcm = microphone.read()

            frame_count += 1

            assert len(pcm) == 1024

            if frame_count % 30 == 0:

                samples = np.frombuffer(
                    pcm,
                    dtype="<i2"
                ).astype(np.float32)

                rms = np.sqrt(
                    np.mean(samples ** 2)
                )

                print(
                    f"Frames: {frame_count} | "
                    f"Size: {len(pcm)} bytes | "
                    f"RMS: {rms:.2f}"
                )

    except KeyboardInterrupt:

        print("\nMicrophone stopped")

    except (sd.PortAudioError, ValueError, RuntimeError) as error:

        print(f"Microphone error: {error}")

    finally:

        microphone.stop()
import argparse
import asyncio
import json

import sounddevice as sd

from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from microphone import Microphone
from speaker import Speaker


class WebSocketClient:

    BASE_URL = "ws://127.0.0.1:8000/api/streaming"

    def __init__(
        self,
        session_id: int,
        direction: str = "outgoing"
    ):

        self._url = (
            f"{self.BASE_URL}/{session_id}/{direction}"
        )

    async def send_audio(
        self,
        websocket,
        microphone: Microphone,
        duration: int
    ):

        frame_count = int(
            duration
            * Microphone.SAMPLE_RATE
            / Microphone.FRAME_SIZE
        )

        microphone.start()

        try:

            print("\nMicrophone started.")
            print("You can speak now.\n")

            for _ in range(frame_count):

                pcm = await asyncio.to_thread(
                    microphone.read
                )

                await websocket.send(pcm)

        finally:

            microphone.stop()

        await websocket.send("stop")

        print("\nAudio stream finished")

    async def receive_results(
        self,
        websocket,
        audio_queue: asyncio.Queue
    ):

        while True:

            message = await websocket.recv()

            if not isinstance(message, str):

                raise RuntimeError(
                    "Unexpected binary message"
                )

            event = json.loads(message)

            event_type = event["type"]

            print(f"Event: {event_type}")

            if event_type == "translation_completed":

                print(
                    "Original:",
                    event["original_text"]
                )

                print(
                    "Translation:",
                    event["translated_text"]
                )

                print(
                    "Metrics:",
                    event["metrics"]
                )

                if event.get("audio_size"):

                    audio = await websocket.recv()

                    if not isinstance(audio, bytes):

                        raise RuntimeError(
                            "Expected binary audio"
                        )

                    if len(audio) != event["audio_size"]:

                        raise RuntimeError(
                            "Invalid audio size"
                        )

                    if not audio.startswith(b"RIFF"):

                        raise RuntimeError(
                            "Invalid WAV audio"
                        )

                    print(
                        f"Audio received: "
                        f"{len(audio)} bytes"
                    )

                    await audio_queue.put(audio)

            elif event_type == "stream_end":

                print(
                    "Stream ended:",
                    event.get("reason")
                )

                return

            elif event_type in (
                "error",
                "translation_failed",
                "queue_full"
            ):

                print(event)

    async def playback_worker(
        self,
        speaker: Speaker,
        audio_queue: asyncio.Queue
    ):

        while True:

            audio = await audio_queue.get()

            try:

                if audio is None:
                    return

                print("Playing translated audio...")

                await asyncio.to_thread(
                    speaker.play,
                    audio
                )

            finally:

                audio_queue.task_done()

    async def run(
        self,
        microphone: Microphone,
        speaker: Speaker,
        duration: int = 15
    ):

        audio_queue = asyncio.Queue()

        async with connect(
            self._url,
            proxy=None,
            max_size=10 * 1024 * 1024
        ) as websocket:

            message = await websocket.recv()

            if not isinstance(message, str):

                raise RuntimeError(
                    "Expected stream_ready event"
                )

            event = json.loads(message)

            if event["type"] != "stream_ready":

                raise RuntimeError(event)

            print("Backend connection ready")

            receiver = asyncio.create_task(
                self.receive_results(
                    websocket,
                    audio_queue
                )
            )

            player = asyncio.create_task(
                self.playback_worker(
                    speaker,
                    audio_queue
                )
            )

            try:

                await self.send_audio(
                    websocket,
                    microphone,
                    duration
                )

                await asyncio.wait_for(
                    receiver,
                    timeout=130
                )

                # Kuyruktaki son seslerin oynatılmasını bekle
                await audio_queue.put(None)

                await player

            finally:

                for task in (receiver, player):

                    if not task.done():
                        task.cancel()

                await asyncio.gather(
                    receiver,
                    player,
                    return_exceptions=True
                )


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Meetlate Audio Bridge"
    )

    parser.add_argument(
        "session_id",
        type=int
    )

    parser.add_argument(
        "--mic",
        type=int,
        default=None,
        help="Microphone device ID"
    )

    parser.add_argument(
        "--speaker",
        type=int,
        default=None,
        help="Speaker device ID"
    )

    parser.add_argument(
        "--duration",
        type=int,
        default=15,
        help="Recording duration in seconds"
    )

    args = parser.parse_args()

    if args.session_id <= 0:
        parser.error("Session ID must be positive")

    if args.duration <= 0:
        parser.error("Duration must be positive")

    try:

        microphone = Microphone(
            device_id=args.mic
        )

        speaker = Speaker(
            device_id=args.speaker
        )

        client = WebSocketClient(
            session_id=args.session_id,
            direction="outgoing"
        )

        asyncio.run(
            client.run(
                microphone=microphone,
                speaker=speaker,
                duration=args.duration
            )
        )

    except KeyboardInterrupt:

        print("\nAudio Bridge stopped")

    except (
        sd.PortAudioError,
        WebSocketException,
        ValueError,
        RuntimeError,
        OSError
    ) as error:

        parser.exit(
            1,
            f"Audio Bridge error: {error}\n"
        )
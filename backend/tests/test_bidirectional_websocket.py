import asyncio
import json
import sys

from io import BytesIO

from websockets import connect
from faster_whisper.audio import decode_audio

from src.engines.tts.piper_engine import PiperEngine


def create_pcm(text: str, language: str) -> bytes:

    wav = PiperEngine.synthesize(
        text,
        language,
        1.0
    )

    audio = decode_audio(
        BytesIO(wav),
        sampling_rate=16000
    )

    pcm = (
        audio.clip(-1, 32767 / 32768) * 32768
    ).astype("<i2").tobytes()

    pcm = pcm.ljust(
        ((len(pcm) + 1023) // 1024) * 1024,
        b"\x00"
    )

    return bytes(32768) + pcm + bytes(32768)


async def test_stream(
    session_id: int,
    direction: str,
    pcm: bytes
):

    url = (
        f"ws://localhost:8000/api/streaming/"
        f"{session_id}/{direction}"
    )

    async with connect(
        url,
        max_size=4 * 1024 * 1024
    ) as websocket:

        ready = json.loads(
            await websocket.recv()
        )

        assert ready["type"] == "stream_ready"
        assert ready["direction"] == direction

        print(f"[{direction}] Connection ready")

        async def send_audio():

            for i in range(0, len(pcm), 1024):

                await websocket.send(
                    pcm[i:i + 1024]
                )

                await asyncio.sleep(0.032)

            await websocket.send("stop")

        async def receive_results():

            completed = 0

            while True:

                message = await websocket.recv()

                event = json.loads(message)

                event_type = event["type"]

                print(
                    f"[{direction}] Event: {event_type}"
                )

                if event_type == "translation_completed":

                    audio = await websocket.recv()

                    assert event["direction"] == direction
                    assert isinstance(audio, bytes)
                    assert audio.startswith(b"RIFF")
                    assert len(audio) == event["audio_size"]
                    assert event["original_text"]
                    assert event["translated_text"]

                    completed += 1

                    print(f"\n[{direction}]")
                    print("Original:", event["original_text"])
                    print("Translation:", event["translated_text"])
                    print("Metrics:", event["metrics"])
                    print("Audio size:", len(audio))

                elif event_type in (
                    "translation_failed",
                    "queue_full",
                    "error"
                ):

                    raise RuntimeError(str(event))

                elif event_type == "stream_end":

                    assert completed == 1

                    return

        tasks = [
            asyncio.create_task(send_audio()),
            asyncio.create_task(receive_results())
        ]

        try:

            await asyncio.wait_for(
                asyncio.gather(*tasks),
                timeout=120
            )

        finally:

            for task in tasks:
                if not task.done():
                    task.cancel()

            await asyncio.gather(
                *tasks,
                return_exceptions=True
            )

        print(f"[{direction}] Test successful")


async def main():

    session_id = int(sys.argv[1])

    outgoing_pcm = create_pcm(
        "Merhaba bugün toplantımıza başlıyoruz.",
        "tr"
    )

    incoming_pcm = create_pcm(
        "Hello, I am ready for the meeting.",
        "en"
    )

    await asyncio.gather(
        test_stream(
            session_id,
            "outgoing",
            outgoing_pcm
        ),
        test_stream(
            session_id,
            "incoming",
            incoming_pcm
        )
    )

    print("\nBidirectional WebSocket test successful")


if __name__ == "__main__":

    asyncio.run(main())
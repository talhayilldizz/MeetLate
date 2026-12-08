import asyncio
import json
import sys
from websockets import connect
from tests.test_streaming_queue import create_pcm


async def main():
    session_id = int(sys.argv[1])
    pcm = create_pcm(
        "Merhaba bugün toplantımıza başlıyoruz."
    )
    url = (
        f"ws://localhost:8000/api/streaming/"
        f"{session_id}/outgoing"
    )
    async with connect(
        url,
        max_size=4 * 1024 * 1024
    ) as websocket:
        ready = json.loads(
            await websocket.recv()
        )
        assert ready["type"] == "stream_ready"
        print("Connection ready:", ready)
        async def receive_results():
            completed = 0
            while True:
                message = await websocket.recv()
                event = json.loads(message)
                print("Event:", event["type"])
                if event["type"] == "translation_completed":
                    audio = await websocket.recv()
                    assert isinstance(audio, bytes)
                    assert len(audio) == event["audio_size"]
                    assert audio.startswith(b"RIFF")
                    completed += 1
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
                    print(
                        "Audio size:",
                        len(audio)
                    )

                elif event["type"] == "stream_end":
                    assert completed == 1
                    return
        receiver = asyncio.create_task(
            receive_results()
        )
        try:
            for i in range(0, len(pcm), 1024):
                frame = pcm[i:i + 1024]
                await websocket.send(frame)
                # Gerçek zamanlı ses akışını simüle et
                await asyncio.sleep(0.032)
            await websocket.send("stop")
            await asyncio.wait_for(
                receiver,
                timeout=120
            )

        finally:
            if not receiver.done():
                receiver.cancel()
            await asyncio.gather(
                receiver,
                return_exceptions=True
            )
        print("\nWebSocket test successful")


if __name__ == "__main__":

    asyncio.run(main())
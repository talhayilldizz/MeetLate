import asyncio
import json
import sys

import httpx

from websockets import connect

from tests.test_streaming_queue import create_pcm


async def main():

    session_id = int(sys.argv[1])

    expected_save = bool(int(sys.argv[2]))

    pcm = create_pcm(
        "Merhaba bugün toplantımıza başlıyoruz."
    )

    http_url = (
        f"http://localhost:8000/api/transcripts/"
        f"session/{session_id}"
    )

    ws_url = (
        f"ws://localhost:8000/api/streaming/"
        f"{session_id}/outgoing"
    )

    async with httpx.AsyncClient(
        trust_env=False
    ) as client:

        response = await client.get(http_url)
        response.raise_for_status()

        before = response.json()

    before_ids = {
        item["id"]
        for item in before
    }

    completed = []

    async with connect(
        ws_url,
        max_size=4 * 1024 * 1024
    ) as websocket:

        ready = json.loads(
            await websocket.recv()
        )

        assert ready["type"] == "stream_ready"

        print("Connection ready")

        async def send_audio():

            for i in range(0, len(pcm), 1024):

                await websocket.send(
                    pcm[i:i + 1024]
                )

                await asyncio.sleep(0.032)

            await websocket.send("stop")

        async def receive_results():

            while True:

                event = json.loads(
                    await websocket.recv()
                )

                print("Event:", event["type"])

                if event["type"] == "translation_completed":

                    audio = await websocket.recv()

                    assert isinstance(audio, bytes)
                    assert audio.startswith(b"RIFF")
                    assert len(audio) == event["audio_size"]

                    assert (
                        event["transcript_saved"]
                        == expected_save
                    )

                    assert (
                        event["transcript_id"] is not None
                    ) == expected_save

                    assert (
                        event["session_end_ms"]
                        - event["session_start_ms"]
                        == event["duration_ms"]
                    )

                    completed.append(event)

                    print(
                        "Original:",
                        event["original_text"]
                    )

                    print(
                        "Translation:",
                        event["translated_text"]
                    )

                    print(
                        "Transcript saved:",
                        event["transcript_saved"]
                    )

                    print(
                        "Transcript ID:",
                        event["transcript_id"]
                    )

                elif event["type"] in (
                    "translation_failed",
                    "queue_full",
                    "error"
                ):
                    raise RuntimeError(str(event))

                elif event["type"] == "stream_end":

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

    assert len(completed) == 1

    # Veritabanı kayıtlarını doğrula
    async with httpx.AsyncClient(
        trust_env=False
    ) as client:

        response = await client.get(http_url)

        response.raise_for_status()

        after = response.json()

    new_records = [
        item for item in after
        if item["id"] not in before_ids
    ]

    if expected_save:

        assert len(new_records) == 1

        transcript = new_records[0]
        event = completed[0]

        assert transcript["id"] == event["transcript_id"]
        assert transcript["session_id"] == session_id
        assert transcript["direction"] == "outgoing"
        assert transcript["speaker_label"] == "self"

        assert (
            transcript["original_text"]
            == event["original_text"]
        )

        assert (
            transcript["translated_text"]
            == event["translated_text"]
        )

        assert (
            transcript["start_ms"]
            == event["session_start_ms"]
        )

        assert (
            transcript["end_ms"]
            == event["session_end_ms"]
        )

        print("Database transcript verified")

    else:

        assert len(new_records) == 0

        print("No transcript stored")

    print("\nStreaming transcript test successful")


if __name__ == "__main__":

    asyncio.run(main())
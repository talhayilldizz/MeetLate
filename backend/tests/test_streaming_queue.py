import asyncio
from contextlib import suppress
from io import BytesIO
from faster_whisper.audio import decode_audio
from src.core.config import DEFAULT_TRANSLATION_MODEL
from src.engines.tts.piper_engine import PiperEngine
from src.pipelines.streaming_pipeline import StreamingPipeline
from src.pipelines.streaming_queue import StreamingQueue


def create_pcm(sentence: str) -> bytes:
    wav = PiperEngine.synthesize(
        sentence,
        "tr",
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


async def main():
    pipeline = StreamingPipeline(
        session_id=1,
        direction="outgoing",
        source_language="tr",
        target_language="en",
        stt_model="small",
        llm_model=DEFAULT_TRANSLATION_MODEL
    )

    queue = StreamingQueue(
        pipeline=pipeline,
        max_size=3
    )

    sentences = [
        "Merhaba bugün toplantımıza başlıyoruz.",
        "Bugünkü projemizin detaylarını konuşacağız."
    ]

    # Test seslerini önceden hazırla
    audio_streams = [
        create_pcm(sentence)
        for sentence in sentences
    ]

    results = []
    submitted = []

    async def on_result(result: dict):

        results.append(result)

        if result["type"] == "translation_completed":

            print("\nTranslation completed")
            print("Original:", result["original_text"])
            print("Translation:", result["translated_text"])
            print("Metrics:", result["metrics"])

        else:

            print("Error:", result)

    worker = asyncio.create_task(
        queue.run(on_result)
    )

    try:

        for pcm in audio_streams:
            for i in range(0, len(pcm), 1024):
                frame = pcm[i:i + 1024]
                event = pipeline.process_frame(frame)
                if event is not None:
                    print("Event:", event["type"])
                    if event["type"] == "speech_end":
                        segment = event["segment"]
                        queue.submit(segment)
                        submitted.append(segment.start_ms)
                        print(
                            "Pending:",
                            queue.pending_count
                        )
                await asyncio.sleep(0)

        await asyncio.wait_for(
            queue.join(),
            timeout=120
        )

        assert len(submitted) == 2
        assert len(results) == 2

        assert all(
            result["type"] == "translation_completed"
            for result in results
        )

        assert [
            result["start_ms"]
            for result in results
        ] == submitted

        print("\nAll translations completed")
        print("FIFO order verified")

    finally:
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker


if __name__ == "__main__":
    asyncio.run(main())

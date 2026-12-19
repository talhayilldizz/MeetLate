import asyncio

from io import BytesIO

from faster_whisper.audio import decode_audio

from src.core.config import DEFAULT_TRANSLATION_MODEL
from src.engines.tts.piper_engine import PiperEngine
from src.pipelines.streaming_pipeline import StreamingPipeline


async def main():

    pipeline = StreamingPipeline(
        session_id=1,
        direction="outgoing",
        source_language="tr",
        target_language="en",
        stt_model="small",
        llm_model=DEFAULT_TRANSLATION_MODEL
    )

    wav = PiperEngine.synthesize(
        "Merhaba bugün toplantımıza başlıyoruz.",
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

    # Frame boyutunu tamamla
    pcm = pcm.ljust(
        ((len(pcm) + 1023) // 1024) * 1024,
        b"\x00"
    )

    # Konuşma öncesi ve sonrası sessizlik
    pcm = bytes(32768) + pcm + bytes(32768)

    for i in range(0, len(pcm), 1024):

        frame = pcm[i:i + 1024]

        event = pipeline.process_frame(frame)

        if event is None:
            continue

        print("Event:", event["type"])

        if event["type"] == "speech_end":

            result = await pipeline.translate_segment(
                event["segment"]
            )

            print("Original:", result["original_text"])
            print("Translation:", result["translated_text"])
            print("Duration:", result["duration_ms"])
            print("Metrics:", result["metrics"])

            print(
                "Audio size:",
                len(result["translated_audio"])
            )


if __name__ == "__main__":

    asyncio.run(main())

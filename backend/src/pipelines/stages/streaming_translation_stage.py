import asyncio
from contextlib import aclosing
from time import perf_counter
from collections.abc import Callable, Awaitable
from src.audio.sentence_buffer import SentenceBuffer
from src.engines.translation.translation_engine import TranslationEngine
from src.engines.tts.piper_engine import PiperEngine
from src.runtime.task_cleanup import finish_before_cancel
from src.pipelines.context import PipelineContext


class StreamingTranslationStage:
    @staticmethod
    async def run(
        context: PipelineContext,
        on_audio: Callable[
            [int, str, bytes],
            Awaitable[None]
        ]
    ) -> dict:
        if not context.original_text.strip():
            raise ValueError("Original text is empty")

        context.translated_text = ""
        start_time = perf_counter()
        sentence_buffer = SentenceBuffer()
        queue: asyncio.Queue[str | None] = (
            asyncio.Queue(maxsize=4)
        )

        translation_chunks = []
        first_sentence_ms = None
        first_audio_ms = None
        translation_ms = 0.0
        tts_ms = 0.0
        audio_count = 0

        def elapsed_ms():
            return (
                perf_counter() - start_time
            ) * 1000

        async def enqueue_sentence(sentence: str):
            nonlocal first_sentence_ms
            if first_sentence_ms is None:
                first_sentence_ms = elapsed_ms()

            await queue.put(sentence)

        # Streaming translation producer
        async def producer():
            nonlocal translation_ms

            stream = TranslationEngine.translate_stream(
                text=context.original_text,
                source_language=context.input_language,
                target_language=context.output_language,
                model=context.llm_model
            )

            async with aclosing(stream):
                async for chunk in stream:
                    translation_chunks.append(chunk)
                    sentences = sentence_buffer.feed(
                        chunk
                    )

                    for sentence in sentences:
                        await enqueue_sentence(
                            sentence
                        )

            translation_ms = elapsed_ms()
            for sentence in sentence_buffer.flush():
                await enqueue_sentence(sentence)

            # Signal successful completion
            await queue.put(None)

        # Piper TTS Consumer
        async def consumer():
            nonlocal first_audio_ms
            nonlocal tts_ms
            nonlocal audio_count

            while True:
                sentence = await queue.get()
                if sentence is None:
                    break

                tts_start = perf_counter()

                audio = await finish_before_cancel(asyncio.to_thread(
                    PiperEngine.synthesize,
                    sentence,
                    context.output_language,
                    context.tts_speed
                ))

                tts_ms += (
                    perf_counter() - tts_start
                ) * 1000

                if not audio:
                    raise ValueError(
                        "Generated audio is empty"
                    )

                if first_audio_ms is None:
                    first_audio_ms = elapsed_ms()

                audio_count += 1
                await on_audio(
                    audio_count,
                    sentence,
                    audio
                )

        # Concurrent execution
        async with asyncio.TaskGroup() as group:
            group.create_task(producer())
            group.create_task(consumer())

        translated_text = "".join(
            translation_chunks
        ).strip()

        if not translated_text or audio_count == 0:
            raise ValueError(
                "Streaming translation is empty"
            )

        context.translated_text = translated_text

        return {
            "first_sentence_ms": round(
                first_sentence_ms, 2
            ),
            "first_audio_ms": round(
                first_audio_ms, 2
            ),
            "translation_ms": round(
                translation_ms, 2
            ),
            "tts_ms": round(tts_ms, 2),
            "total_ms": round(elapsed_ms(), 2),
            "audio_count": audio_count
        }

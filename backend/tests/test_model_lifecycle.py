import asyncio
import threading
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import HTTPException, UploadFile
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.controllers import (
    model_controller, pipeline_controller, sessions_controller,
    settings_controller, streaming_controller, translation_controller
)
from src.core.config import DEFAULT_TRANSLATION_MODEL
from src.database import init_db
from src.database.base import Base
from src.engines.llm.ollama_engine import OllamaEngine
from src.engines.translation.translation_engine import TranslationEngine
from src.models.settings import Settings
from src.pipelines.streaming_queue import StreamingQueue
from src.runtime import model_lifecycle, report_task_manager
from src.runtime.connection_manager import ConnectionManager
from src.runtime.model_manager import ModelManager
from src.runtime.model_preloader import ModelPreloader
from src.schemas.pipeline_schema import PipelineRequest
from src.schemas.sessions_schema import SessionCreate
from src.schemas.settings_schema import SettingsUpdate
from src.schemas.translation_schema import TranslationRequest

GEMMA = "translategemma:4b"
QWEN = "qwen3:8b"
CONFIG = dict(
    stt_model="small", llm_model=GEMMA, source_language="tr", target_language="en"
)


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        engine = create_async_engine("sqlite+aiosqlite://")
        self.addAsyncCleanup(engine.dispose)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.db = async_sessionmaker(engine, expire_on_commit=False)
        self.lock = asyncio.Lock()
        self.connections = ConnectionManager()
        self.models = ModelManager()
        self.reports = report_task_manager.ReportTaskManager()
        self.addAsyncCleanup(self.reports.shutdown)
        for module in (
            model_lifecycle, report_task_manager, init_db, model_controller,
            pipeline_controller, sessions_controller, settings_controller,
            streaming_controller, translation_controller
        ):
            for name, value in (
                ("model_lifecycle_lock", self.lock),
                ("connection_manager", self.connections),
                ("model_manager", self.models),
                ("AsyncSessionLocal", self.db)
            ):
                if hasattr(module, name):
                    self.enterContext(patch.object(module, name, value))

        await init_db.init_db()
        self.events = []

        async def prepare(**configuration):
            self.events.append(("prepare", configuration["llm_model"]))
            return {"status": "ready", "metrics": {"total_ms": 10}}

        async def unload(model):
            self.events.append(("unload", model))

        async def run(session_id):
            self.events.append(("run", self.models.get_status()["status"]))
            return SimpleNamespace(workflow_id="test", total_duration_ms=1)

        self.prepare = self.enterContext(patch.object(ModelPreloader, "prepare", side_effect=prepare))
        self.unload = self.enterContext(patch.object(OllamaEngine, "unload", side_effect=unload))
        self.run_report = self.enterContext(patch.object(
            report_task_manager.ReportWorkflow, "run", side_effect=run
        ))
        self.blocker = self.enterContext(patch.object(
            report_task_manager.ReportStore, "get_generation_blocker", return_value=None
        ))

    async def preload(self, force=False):
        async with self.db() as db:
            return await model_controller.ModelController.preload(db, force)

    async def start(self):
        async with self.db() as db:
            return await sessions_controller.SessionController.start_session(db, SessionCreate())

    async def translate(self):
        async with self.db() as db:
            return await translation_controller.TranslationController.translate(
                db, TranslationRequest(text="Hello", direction="incoming")
            )

    async def test_startup_upgrades_only_old_default_and_caches(self):
        self.assertEqual(DEFAULT_TRANSLATION_MODEL, GEMMA)
        async with self.db() as db:
            settings = await db.get(Settings, 1)
            settings.llm_model = QWEN
            settings.save_transcript = 1
            await db.commit()
        await init_db.init_db()
        async with self.db() as db:
            settings = await db.get(Settings, 1)
            self.assertEqual(settings.llm_model, GEMMA)
            self.assertEqual(settings.save_transcript, 1)
        self.assertFalse((await self.preload())["cached"])
        self.assertTrue((await self.preload())["cached"])
        self.assertEqual(self.events, [("unload", QWEN), ("prepare", GEMMA)])
        self.assertTrue(self.models.is_ready_for("small", GEMMA, "en", "tr"))

    async def test_report_order_and_skipped_report(self):
        await self.preload()
        self.events.clear()
        await self.reports._run_report(1, manual=True)
        self.assertEqual(self.events, [
            ("unload", GEMMA), ("run", "idle"), ("unload", QWEN), ("prepare", GEMMA)
        ])
        self.assertTrue(self.models.is_ready_for(**CONFIG))
        self.blocker.return_value = SimpleNamespace(value="skipped")
        self.events.clear()
        await self.reports._run_report(2)
        self.assertFalse(self.events)

    async def test_invalid_preload_result_fails_closed(self):
        self.prepare.side_effect = None
        self.prepare.return_value = {"status": "failed", "metrics": {}}
        with self.assertLogs(level="ERROR"), self.assertRaises(HTTPException):
            await self.preload()
        self.assertFalse(self.models.is_ready_for(**CONFIG))
        self.assertEqual(self.models.get_status()["status"], "failed")

    async def test_cancel_during_warmup_waits_only_for_current_call(self):
        entered, release = threading.Event(), threading.Event()

        def synthesize(*args):
            entered.set()
            release.wait(5)
            return b"wav"

        with patch("src.runtime.model_preloader.PiperEngine.synthesize", side_effect=synthesize) as tts:
            task = asyncio.create_task(ModelPreloader.warmup_tts("tr"))
            self.assertTrue(await asyncio.to_thread(entered.wait, 2))
            task.cancel()
            await asyncio.sleep(0)
            self.assertFalse(task.done())
            release.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
            tts.assert_called_once()

    async def test_workflow_error_restores_translation(self):
        await self.preload()
        self.run_report.side_effect = RuntimeError()
        with self.assertLogs(report_task_manager.logger, level="ERROR"):
            await self.reports._run_report(1)
        self.assertEqual(self.events[-2:], [("unload", QWEN), ("prepare", GEMMA)])
        self.assertTrue(self.models.is_ready_for(**CONFIG))

    async def test_translation_unload_failure_prevents_report(self):
        await self.preload()
        self.unload.side_effect = RuntimeError()
        with self.assertLogs(report_task_manager.logger, level="ERROR"):
            await self.reports._run_report(1)
        self.run_report.assert_not_awaited()
        self.assertEqual(self.models.get_status()["status"], "failed")
        self.assertFalse(self.models.is_ready_for(**CONFIG))
        with self.assertRaises(HTTPException) as error:
            await self.translate()
        self.assertEqual(error.exception.status_code, 503)

    async def test_agent_unload_failure_blocks_preload_until_retry(self):
        await self.preload()
        self.unload.side_effect = [None, RuntimeError(), RuntimeError(), None]
        with self.assertLogs(level="ERROR"):
            await self.reports._run_report(1)
            self.assertEqual(self.models.get_status()["status"], "failed")
            with self.assertRaises(HTTPException):
                await self.preload()
        self.prepare.assert_awaited_once()
        self.assertFalse(self.models.is_ready_for(**CONFIG))
        await self.preload()
        self.unload.assert_awaited_with(model=QWEN)
        self.assertTrue(self.models.is_ready_for(**CONFIG))

    async def test_failed_restore_does_not_reuse_metrics(self):
        await self.preload()
        self.prepare.side_effect = RuntimeError()
        with self.assertLogs(level="ERROR"):
            await self.reports._run_report(1)
        status = self.models.get_status()
        self.assertEqual(status["status"], "failed")
        self.assertIsNone(status["metrics"])
        self.assertFalse(self.models.is_ready_for(**CONFIG))

    async def test_active_meeting_blocks_switch_and_waits_outside_lock(self):
        await self.preload()
        await self.start()
        with self.assertRaises(HTTPException) as error:
            await self.preload(force=True)
        self.assertEqual(error.exception.status_code, 409)
        self.assertTrue((await self.preload())["cached"])
        async with self.db() as db:
            with self.assertRaises(HTTPException) as error:
                await settings_controller.SettingsController.update_settings(
                    db, SettingsUpdate(stt_model="tiny")
                )
            self.assertEqual(error.exception.status_code, 409)

        waiting = asyncio.Event()

        async def wait(delay):
            waiting.set()
            await asyncio.Future()

        with patch.object(model_lifecycle, "asyncio", SimpleNamespace(sleep=wait)):
            self.reports.schedule(1)
            await asyncio.wait_for(waiting.wait(), 2)
            self.assertFalse(self.lock.locked())
            self.run_report.assert_not_awaited()
            await self.reports.shutdown()

    async def test_shutdown_during_workflow_unloads_without_preload(self):
        await self.preload()
        entered = asyncio.Event()

        async def block(session_id):
            entered.set()
            await asyncio.Future()

        self.run_report.side_effect = block
        self.reports.schedule(1)
        await asyncio.wait_for(entered.wait(), 2)
        with self.assertRaises(HTTPException) as error:
            await self.start()
        self.assertEqual(error.exception.status_code, 503)
        await self.reports.shutdown()
        self.assertEqual(self.events[-1], ("unload", QWEN))
        self.assertFalse(self.models.is_ready_for(**CONFIG))
        self.assertFalse(self.lock.locked())

    async def test_shutdown_during_agent_unload_keeps_lock(self):
        await self.preload()
        entered, release = asyncio.Event(), asyncio.Event()

        async def unload(model):
            if model == QWEN:
                entered.set()
                await release.wait()

        self.unload.side_effect = unload
        self.reports.schedule(1)
        await asyncio.wait_for(entered.wait(), 2)
        shutdown = asyncio.create_task(self.reports.shutdown())
        await asyncio.sleep(0)
        self.assertTrue(self.lock.locked())
        self.assertFalse(shutdown.done())
        release.set()
        await asyncio.wait_for(shutdown, 2)
        self.assertFalse(self.lock.locked())
        self.prepare.assert_awaited_once()
        self.assertFalse(self.models.is_ready_for(**CONFIG))

    async def test_rest_translation_blocks_report_until_cancelled_inference_finishes(self):
        await self.preload()
        entered, release = asyncio.Event(), asyncio.Event()

        async def translate(**kwargs):
            entered.set()
            await release.wait()
            return "Merhaba"

        with patch.object(TranslationEngine, "translate", side_effect=translate) as engine:
            request = asyncio.create_task(self.translate())
            await asyncio.wait_for(entered.wait(), 2)
            engine.assert_awaited_once_with(
                text="Hello", source_language="en", target_language="tr", model=GEMMA
            )
            request.cancel()
            report = asyncio.create_task(self.reports._run_report(1))
            await asyncio.sleep(0)
            self.assertTrue(self.lock.locked())
            self.run_report.assert_not_awaited()
            release.set()
            with self.assertRaises(asyncio.CancelledError):
                await request
            await asyncio.wait_for(report, 2)
            self.run_report.assert_awaited_once()

    async def test_rest_pipeline_blocks_preload_even_after_session_stop(self):
        await self.preload()
        meeting = await self.start()
        entered, release = asyncio.Event(), asyncio.Event()

        async def pipeline(context):
            entered.set()
            await release.wait()
            raise ValueError("test")

        with patch.object(pipeline_controller.SpeechToSpeechPipeline, "run", side_effect=pipeline):
            async with self.db() as db:
                request = asyncio.create_task(pipeline_controller.PipelineController.translate_audio(
                    db, UploadFile(BytesIO(b"test")),
                    PipelineRequest(session_id=meeting.id, direction="outgoing")
                ))
                await asyncio.wait_for(entered.wait(), 2)
                async with self.db() as stop_db:
                    await sessions_controller.SessionController.stop_session(stop_db, meeting.id)
                preload = asyncio.create_task(self.preload(force=True))
                await asyncio.sleep(0)
                self.assertFalse(preload.done())
                self.prepare.assert_awaited_once()
                release.set()
                with self.assertRaises(HTTPException):
                    await request
                await asyncio.wait_for(preload, 2)
                self.assertEqual(self.prepare.await_count, 2)

    async def test_websocket_registration_waits_for_report(self):
        await self.preload()
        entered, release = asyncio.Event(), asyncio.Event()

        async def run(session_id):
            entered.set()
            await release.wait()
            return SimpleNamespace(workflow_id="test", total_duration_ms=1)

        self.run_report.side_effect = run
        report = asyncio.create_task(self.reports._run_report(1))
        await asyncio.wait_for(entered.wait(), 2)
        socket = AsyncMock()
        connection = asyncio.create_task(
            streaming_controller.StreamingController.connect(socket, 1, "incoming")
        )
        await asyncio.sleep(0)
        socket.accept.assert_awaited_once()
        self.assertFalse(self.connections.has_connections)
        release.set()
        await asyncio.wait_for(asyncio.gather(connection, report), 2)
        self.assertEqual(socket.close.await_args.kwargs["code"], 1008)
        self.assertFalse(self.connections.has_connections)

    async def test_stopping_stream_retains_slot_through_native_work(self):
        await self.preload()
        entered, release = threading.Event(), threading.Event()
        stop = self.connections.register(1, "outgoing")

        async def segment(data):
            entered.set()
            await asyncio.to_thread(release.wait, 5)
            return {"metrics": {}}

        queue = StreamingQueue(SimpleNamespace(translate_segment=segment))
        queue.submit(SimpleNamespace(start_ms=0, end_ms=100))
        deliver = AsyncMock()

        async def worker():
            try:
                await queue.run(deliver)
            finally:
                self.connections.unregister(1, "outgoing", stop)

        task = asyncio.create_task(worker())
        self.assertTrue(await asyncio.to_thread(entered.wait, 2))
        self.connections.request_stop(1)
        task.cancel()
        report = asyncio.create_task(self.reports._run_report(1))
        await asyncio.sleep(0)
        task.cancel()
        await asyncio.sleep(0)
        self.assertTrue(self.connections.has_connections)
        self.assertFalse(self.lock.locked())
        self.run_report.assert_not_awaited()
        with self.assertRaises(HTTPException):
            await self.preload(force=True)
        release.set()
        with self.assertRaises(asyncio.CancelledError):
            await task
        await asyncio.wait_for(report, 2)
        self.run_report.assert_awaited_once()
        deliver.assert_not_awaited()


class OllamaTests(unittest.IsolatedAsyncioTestCase):
    async def test_waits_until_model_disappears(self):
        responses = iter([
            {"models": [{"name": QWEN}]}, {"done": True},
            {"models": [{"model": QWEN}]}, {"models": []}
        ])
        calls = []

        def handle(request):
            calls.append(request.url.path)
            return httpx.Response(200, json=next(responses))

        client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        with patch("httpx.AsyncClient", return_value=client):
            await OllamaEngine.unload(QWEN)
        self.assertEqual(calls, ["/api/ps", "/api/generate", "/api/ps", "/api/ps"])

    async def test_http_success_with_unload_error_is_failure(self):
        responses = iter([{"models": [{"name": GEMMA}]}, {"error": "failed"}])
        transport = httpx.MockTransport(lambda request: httpx.Response(200, json=next(responses)))
        with patch("httpx.AsyncClient", return_value=httpx.AsyncClient(transport=transport)):
            with self.assertRaises(RuntimeError):
                await OllamaEngine.unload(GEMMA)

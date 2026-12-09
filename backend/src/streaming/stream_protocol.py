import asyncio

from fastapi import WebSocket


class StreamProtocol:

    def __init__(
        self,
        websocket: WebSocket,
        send_lock: asyncio.Lock
    ):
        self._websocket = websocket
        self._send_lock = send_lock

    async def send_event(self, event: dict) -> None:

        async with self._send_lock:
            await self._websocket.send_json(event)

    async def send_result(
        self,
        metadata: dict,
        audio: bytes | None = None
    ) -> None:

        metadata = dict(metadata)

        async with self._send_lock:

            if audio is not None:
                metadata["audio_size"] = len(audio)
                metadata["audio_format"] = "wav"

            await self._websocket.send_json(metadata)

            if audio is not None:
                await self._websocket.send_bytes(audio)
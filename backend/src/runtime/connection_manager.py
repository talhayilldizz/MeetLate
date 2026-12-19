import asyncio


class ConnectionManager:
    def __init__(self):
        self._closing = False
        self._idle = asyncio.Event()
        self._idle.set()
        self._connections: dict[
            tuple[int, str],
            asyncio.Event
        ] = {}

    def register(
        self,
        session_id: int,
        direction: str
    ) -> asyncio.Event | None:
        key = (session_id, direction)
        if self._closing or key in self._connections:
            return None
        stop_event = asyncio.Event()
        self._idle.clear()
        self._connections[key] = stop_event
        return stop_event

    def unregister(
        self,
        session_id: int,
        direction: str,
        stop_event: asyncio.Event
    ) -> None:
        key = (session_id, direction)
        if self._connections.get(key) is stop_event:
            self._connections.pop(key, None)
            if not self._connections:
                self._idle.set()

    @property
    def has_connections(self) -> bool:
        return bool(self._connections)

    async def wait_until_idle(self) -> None:
        await self._idle.wait()

    def startup(self) -> None:
        self._closing = False

    async def shutdown(self) -> None:
        self._closing = True
        for event in self._connections.values():
            event.set()
        await self.wait_until_idle()

    def is_connected(
        self,
        session_id: int,
        direction: str
    ) -> bool:
        return (
            session_id,
            direction
        ) in self._connections

    def get_active_connections(self) -> list[dict]:
        return [
            {
                "session_id": session_id,
                "direction": direction,
                "stopping": stop_event.is_set()
            }
            for (
                session_id,
                direction
            ), stop_event in self._connections.items()
        ]

    def request_stop(self, session_id: int) -> int:
        count = 0
        for (sid, _), stop_event in self._connections.items():
            if sid == session_id:
                stop_event.set()
                count += 1

        return count


connection_manager = ConnectionManager()

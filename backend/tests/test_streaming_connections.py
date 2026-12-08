import asyncio
import json
import sys

import httpx

from websockets import connect
from websockets.exceptions import ConnectionClosedError


BASE_URL = "ws://localhost:8000/api/streaming"


async def check_ready(websocket):

    event = json.loads(
        await websocket.recv()
    )

    assert event["type"] == "stream_ready"


async def check_end(websocket, reason):

    event = json.loads(
        await websocket.recv()
    )

    assert event["type"] == "stream_end"
    assert event["reason"] == reason

    await websocket.wait_closed()

    assert websocket.close_code == 1000


async def main():

    session_id = int(sys.argv[1])

    outgoing_url = (
        f"{BASE_URL}/{session_id}/outgoing"
    )

    incoming_url = (
        f"{BASE_URL}/{session_id}/incoming"
    )

    # Test 1: İlk bağlantı
    async with connect(outgoing_url) as outgoing:

        await check_ready(outgoing)

        print("Outgoing connection accepted")

        # Test 2: Aynı yönde ikinci bağlantı
        try:

            async with connect(outgoing_url) as duplicate:

                await duplicate.recv()

        except ConnectionClosedError as exc:

            assert exc.rcvd is not None
            assert exc.rcvd.code == 1008
            assert exc.rcvd.reason == "Stream already connected"

            print("Duplicate connection rejected")

        else:

            raise AssertionError(
                "Duplicate connection was accepted"
            )

        await outgoing.send("stop")

        await check_end(
            outgoing,
            "client_stopped"
        )

    # Test 3: Kapanan bağlantının ardından
    # tekrar bağlanabilme
    for attempt in range(20):

        outgoing = await connect(outgoing_url)

        try:

            await check_ready(outgoing)

            break

        except ConnectionClosedError as exc:

            await outgoing.close()

            if (
                exc.rcvd is None
                or exc.rcvd.reason != "Stream already connected"
            ):

                raise

            await asyncio.sleep(0.05)

    else:

        raise AssertionError("Reconnect failed")

    try:

        print("Outgoing reconnection successful")

        # Test 4: Diğer yönün kabul edilmesi
        async with connect(incoming_url) as incoming:

            await check_ready(incoming)

            print("Incoming connection accepted")

            # Test 5: Toplantıyı REST API ile bitir
            async with httpx.AsyncClient(
                trust_env=False
            ) as client:

                response = await client.post(
                    f"http://localhost:8000/api/sessions/"
                    f"{session_id}/stop"
                )

                response.raise_for_status()

            print("Meeting stopped")

            await asyncio.gather(
                check_end(outgoing, "meeting_ended"),
                check_end(incoming, "meeting_ended")
            )

            print("Outgoing connection closed")
            print("Incoming connection closed")

    finally:

        await outgoing.close()

    print("\nAll connection manager tests passed")


if __name__ == "__main__":

    asyncio.run(
        asyncio.wait_for(
            main(),
            timeout=30
        )
    )
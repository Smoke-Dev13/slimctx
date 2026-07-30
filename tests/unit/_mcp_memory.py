"""In-memory client/server transport for MCP tests.

mcp 2.0 dropped the ``create_connected_server_and_client_session`` helper that
mcp 1.x exposed from ``mcp.shared.memory``. The lower-level
``create_client_server_memory_streams`` is still provided, so we rebuild the
convenience wrapper here for the gateway tests: it runs an MCP ``Server`` on an
in-memory stream pair and yields a connected, initialised ``ClientSession``.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

import anyio
from mcp.client.session import ClientSession
from mcp.server import Server
from mcp.shared.memory import create_client_server_memory_streams


@asynccontextmanager
async def create_connected_server_and_client_session(
    server: Server[Any],
    raise_exceptions: bool = False,
) -> AsyncGenerator[ClientSession, None]:
    """Yield a ClientSession connected to *server* over in-memory streams."""
    # Accept a high-level MCPServer by unwrapping to its low-level server.
    lowlevel = getattr(server, "_lowlevel_server", server)

    async with create_client_server_memory_streams() as (client_streams, server_streams):
        client_read, client_write = client_streams
        server_read, server_write = server_streams

        async with anyio.create_task_group() as tg:
            tg.start_soon(
                lambda: lowlevel.run(
                    server_read,
                    server_write,
                    lowlevel.create_initialization_options(),
                    raise_exceptions=raise_exceptions,
                )
            )
            try:
                async with ClientSession(
                    read_stream=client_read,
                    write_stream=client_write,
                ) as client_session:
                    await client_session.initialize()
                    yield client_session
            finally:
                tg.cancel_scope.cancel()

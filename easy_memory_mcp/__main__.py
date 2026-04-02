"""Command-line entry point for easy_memory_mcp.

Usage::

    python -m easy_memory_mcp                          # stdio (default)
    python -m easy_memory_mcp --transport sse          # SSE over HTTP
    python -m easy_memory_mcp --transport sse --port 8135
    python -m easy_memory_mcp --transport streamable-http --port 8135

Transport modes:

- **stdio** — for Claude Code, Cursor, and other desktop MCP clients that
  spawn the server as a child process.
- **sse** — Server-Sent Events over HTTP; useful for web-based agents or
  when running the server as a persistent daemon.
- **streamable-http** — full HTTP request/response; most flexible for cloud
  deployments.
"""

from __future__ import annotations

import argparse

from .server import server


def main():
    """Parse CLI arguments and start the MCP server.

    ``--transport`` defaults to ``stdio``. When using ``sse`` or
    ``streamable-http``, ``--port`` sets the listening port (default 8135)
    and the server binds to all interfaces (``0.0.0.0``).
    """
    parser = argparse.ArgumentParser(description="Easy Memory MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="Transport protocol (default: stdio)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8135,
        help="Port for HTTP-based transports (default: 8135)",
    )
    args = parser.parse_args()

    if args.transport in ("sse", "streamable-http"):
        server.settings.port = args.port
        server.settings.host = "0.0.0.0"
        # Preload embedding model before accepting connections so that
        # the first tool call does not block and time out the MCP client.
        from .server import get_store
        store = get_store()
        store._embedder.embed_one("warmup")

    server.run(transport=args.transport)


if __name__ == "__main__":
    main()

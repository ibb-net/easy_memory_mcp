from __future__ import annotations

import argparse

from .server import server


def main():
    parser = argparse.ArgumentParser(description="Easy Memory MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
    )
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    if args.transport in ("sse", "streamable-http"):
        server.settings.port = args.port
        server.settings.host = "0.0.0.0"

    server.run(transport=args.transport)


if __name__ == "__main__":
    main()

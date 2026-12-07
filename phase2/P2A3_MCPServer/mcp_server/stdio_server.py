"""The server over the real stdio transport: read one JSON-RPC request per line
from stdin, write one JSON-RPC reply per line to stdout. This is how MCP desktop
clients launch a local server as a subprocess.

Try it:
    echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
        | python -m mcp_server.stdio_server key-analyst
"""
from __future__ import annotations

import sys

from .bootstrap import build_server


def main() -> None:
    api_key = sys.argv[1] if len(sys.argv) > 1 else "key-analyst"
    server = build_server()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        sys.stdout.write(server.dispatch(line, api_key) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()

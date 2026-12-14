from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from .config import ConfigError, load_config
from .server import build_server


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Expose configured CLIs through MCP")
    parser.add_argument("--config", required=True, help="Path to the CLI2MCP YAML configuration")
    parser.add_argument("--bindings-policy", type=Path, help="Enable owner-approved HTTP bindings using this JSON policy")
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        help="Override the transport configured in YAML",
    )
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    args = parse_args()
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr, flush=True)
        return 2
    transport = args.transport or config.server.transport
    if args.bindings_policy:
        from .binding_http import build_binding_server
        if transport != "streamable-http":
            print("bindings require streamable-http", file=sys.stderr)
            return 2
        try:
            server = build_binding_server(config,args.bindings_policy.resolve())
        except (OSError,ValueError,TypeError,KeyError) as exc:
            print(f"binding policy/state error: {exc}", file=sys.stderr)
            return 2
    else:
        server = build_server(config)
    if transport == "stdio":
        asyncio.run(server.run_stdio_async())
    else:
        asyncio.run(server.run_streamable_http_async())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

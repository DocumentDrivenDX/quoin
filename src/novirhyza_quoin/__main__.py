"""Run the prototype on this machine: `python -m novirhyza_quoin init`, then `serve`."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from batten.hosting.local import LocalSettings

from .app import application
from .demo import DemoModel
from .host import demo_binding, install, opened
from .recorded import RecordedWeb
from .search import binding


async def run(args: argparse.Namespace) -> None:
    data = args.data.resolve()
    models = demo_binding(DemoModel(args.pause))
    app = application(args.assets.resolve(), models, binding(data), RecordedWeb())
    settings = LocalSettings(
        data,
        args.port,
        max_concurrency=8,
        timeout_seconds=30.0,
        max_body_bytes=65_536,
        max_sessions=64,
        session_ttl_seconds=28_800.0,
    )
    if args.command == "init":
        await install(app, settings)
        print("Installed Quoin with fabricated people, engagements and documents.")
        return
    async with opened(app, settings) as host:
        print(f"Quoin: http://127.0.0.1:{args.port}/apps/quoin/", flush=True)
        await host.local.serve()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m novirhyza_quoin",
        description="Quoin on one machine with fabricated data and a demo model. "
        "It answers this machine only, and anyone on it can sign in as any of the people.",
    )
    parser.add_argument("command", choices=["init", "serve"])
    parser.add_argument("--data", type=Path, default=Path(".local/quoin"))
    parser.add_argument("--assets", type=Path, default=Path("web/dist"))
    parser.add_argument("--port", type=int, default=8300)
    parser.add_argument(
        "--pause", type=float, default=0.04, help="seconds between the demo's words"
    )
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()

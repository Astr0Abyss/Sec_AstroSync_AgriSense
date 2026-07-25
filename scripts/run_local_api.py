"""Run the local FastAPI server with psycopg-compatible Windows asyncio."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))


def main() -> None:
    config = uvicorn.Config(
        "agrisense_api.main:app",
        host="127.0.0.1",
        port=3001,
        log_level="info",
    )
    server = uvicorn.Server(config)
    if sys.platform == "win32":
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(server.serve())
        return
    asyncio.run(server.serve())


if __name__ == "__main__":
    main()

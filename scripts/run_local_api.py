"""Run the local API with the Windows event loop required by psycopg async."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, str(REPOSITORY_ROOT / "apps" / "api"))
load_dotenv(REPOSITORY_ROOT / ".env.local", override=True)

configuration = uvicorn.Config(
    "agrisense_api.main:app",
    host="127.0.0.1",
    port=3001,
)
server = uvicorn.Server(configuration)
asyncio.run(server.serve())

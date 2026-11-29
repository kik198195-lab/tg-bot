# то же, что «вход.py» (латинское имя — чтобы удобно запускать из терминала)
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import вход  # noqa: E402

asyncio.run(вход.main())

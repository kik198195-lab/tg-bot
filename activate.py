# то же, что «активировать.py» (латинское имя — чтобы удобно запускать из терминала)
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
runpy.run_path(str(Path(__file__).resolve().parent / "активировать.py"), run_name="__main__")

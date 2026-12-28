"""Starts Kitchen Table in the background, from any folder. Used by "start with the computer" (kitchen/desktop.py)."""
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = ["kitchen.desktop", sys.argv[1] if len(sys.argv) > 1 else "quiet"]
runpy.run_module("kitchen.desktop", run_name="__main__", alter_sys=True)

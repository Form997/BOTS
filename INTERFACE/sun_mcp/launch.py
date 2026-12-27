"""Absolute-path STDIO entrypoint for MCP desktop applications.

This launcher is intentionally read-only. Local interactive testing must use the
separate explicit module command described in the README.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if __name__ == '__main__':
    if len(sys.argv) != 1:
        raise SystemExit('The external client launcher is read-only and takes no arguments.')
    from INTERFACE.sun_mcp.__main__ import main
    main()

"""Absolute-path read-only launcher for an explicitly selected local owner."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))

if __name__ == '__main__':
    if len(sys.argv)!=5 or sys.argv[1]!='--runtime-port' or sys.argv[3]!='--runtime-token-file':
        raise SystemExit('Shared MCP launcher only accepts --runtime-port PORT --runtime-token-file FILE.')
    from INTERFACE.sun_mcp.__main__ import main
    main()

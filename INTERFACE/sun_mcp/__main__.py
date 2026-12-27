"""MCP STDIO for Sun using the official Python SDK. No public transport."""
import argparse
from typing import Annotated, Literal
from pydantic import Field
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from INTERFACE.sun_dashboard.export import run_scenario
from .session import SunSession
from INTERFACE.sun_runtime.access import RuntimeReader
from DCL.life import LifeError

SHA = Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]
Warmth = Annotated[int, Field(strict=True, ge=0, le=100)]
Binary = Annotated[int, Field(strict=True, ge=0, le=1)]
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
STOP = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False)


def create_server(state):
    server=FastMCP('HAI DAT Sun',
                   instructions='Synthetic DCL experiment. Report observations as synthetic. Do not claim biological life, consciousness, authenticated Manager approval, or access to real sensors.',
                   log_level='WARNING')

    @server.tool(annotations=READ)
    def sun_describe() -> dict:
        """Describe available operations and their authorization boundary."""
        status=state.status()
        return {'entity':'Sun','protocol':'MCP stdio','mode':status['mode'],
                'source':'synthetic_environment','can_receive_signal':state.interactive,
                'can_stop':state.interactive,'external_access':False,
                'identity_scope':status['identity_scope'],'background_clock':status['continuous_background'],
                'communication':'typed synthetic signals and structured responses only'}

    @server.tool(annotations=READ)
    def sun_status() -> dict:
        """Read the committed DCL life, mission, and trace state."""
        return state.status()

    @server.tool(annotations=READ)
    def sun_memory() -> dict:
        """Read synthetic receipt memories and computational replay evidence."""
        return state.memory()

    @server.tool(annotations=READ)
    def sun_projection() -> dict:
        """Export a small read-only state envelope for HOLO-3D or another viewer."""
        return state.projection()

    if not isinstance(state, RuntimeReader):
        @server.tool(annotations=READ)
        def sun_inspect_scenario(scenario: Literal['recovery','unknown','stop']) -> dict:
            """Run an isolated fixed synthetic experiment; return only its final state and evidence, never modify this session."""
            data=run_scenario(scenario)
            return {'scenario':scenario,'source':'synthetic_environment',
                    'trace_sha256':data['trace_sha256'],'replay_verified':data['replay_verified'],
                    'vault_verified':data['vault_verified'],'final':data['frames'][-1],
                    'memories':data['memories']}

    if isinstance(state, RuntimeReader):
        @server.tool(annotations=READ)
        def sun_snapshot() -> dict:
            """Read the existing runtime's committed identity, projection and verified memory at one revision."""
            return state.snapshot()

    if state.interactive:
        @server.tool(annotations=WRITE)
        def sun_receive_signal(expected_trace_sha256: SHA,
                               warmth: Warmth | None=None, food_near: Binary | None=None,
                               water_near: Binary | None=None, greeting: Binary | None=None) -> dict:
            """Advance ONE synthetic DCL frame, optionally greet Sun. Missing signals are unknown. Use the exact current trace hash. No real sensing."""
            return state.advance(expected_trace_sha256, {'warmth':warmth,'food_near':food_near,
                                                         'water_near':water_near,'greeting':greeting})

        @server.tool(annotations=STOP)
        def sun_stop(expected_trace_sha256: SHA) -> dict:
            """Stop this local synthetic session irreversibly. Not authenticated Manager control; no external systems."""
            return state.stop(expected_trace_sha256)

    return server


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interactive',action='store_true',
                        help='Explicitly permit only bounded synthetic signal and stop tools in this local process.')
    parser.add_argument('--runtime-port',type=int,help='Read an existing private loopback runtime instead of creating a demo.')
    parser.add_argument('--runtime-token-file',help='Private capability file used by the runtime owner.')
    args=parser.parse_args()
    if (args.runtime_port is not None) != (args.runtime_token_file is not None):
        parser.error('Both --runtime-port and --runtime-token-file are required.')
    if args.interactive and args.runtime_port is not None:
        parser.error('Shared runtime is read-only; do not use --interactive.')
    try:
        state=(RuntimeReader(args.runtime_port,args.runtime_token_file) if args.runtime_port is not None
               else SunSession(interactive=args.interactive))
    except LifeError as exc:
        parser.exit(1, f"Sun MCP refused: {exc}\n")
    try:
        create_server(state).run(transport='stdio')
    finally:
        state.close()


if __name__=='__main__':
    main()

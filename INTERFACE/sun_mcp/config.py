"""Print client-specific read-only configuration using this computer's actual paths."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
READ_TOOLS=('sun_describe','sun_status','sun_memory','sun_projection','sun_inspect_scenario')
SHARED_TOOLS=('sun_describe','sun_status','sun_memory','sun_projection','sun_snapshot')
CLIENTS=('copilot-repo','codex','claude-code','claude-desktop','gemini-cli','antigravity','deepseek-harness','vscode')

def config(client, *, executable=None, root=ROOT, runtime_port=None, runtime_token_file=None):
    """Return only data for an operator to review/paste; never modify settings."""
    if client not in CLIENTS:
        raise ValueError('Unsupported client')
    shared=runtime_port is not None or runtime_token_file is not None
    if shared and (type(runtime_port) is not int or not 1<=runtime_port<=65535 or not runtime_token_file):
        raise ValueError('Specify local runtime port and capability file together.')
    if client=='copilot-repo' and shared:
        raise ValueError('Cloud repo MCP cannot reach your private loopback runtime.')
    if client=='copilot-repo':
        return {'mcpServers':{'sun':{'type':'local','command':'python3','args':['-m','INTERFACE.sun_mcp'],'tools':list(READ_TOOLS)}}}
    command=str(Path(executable or sys.executable).absolute())
    launch=str(Path(root).absolute()/'INTERFACE/sun_mcp/launch.py')
    args=[launch]
    if shared:
        args=[str(Path(root).absolute()/'INTERFACE/sun_mcp/shared_launch.py'),
              '--runtime-port',str(runtime_port),'--runtime-token-file',str(Path(runtime_token_file).expanduser().absolute())]
    server={'command':command,'args':args}
    if client=='codex':
        # JSON string escaping is also valid for TOML basic strings with these paths.
        return '[mcp_servers.sun]\ncommand = '+json.dumps(command,ensure_ascii=False)+'\nargs = '+json.dumps(args,ensure_ascii=False)+'\n'
    if client=='claude-code':
        server={'type':'stdio',**server}
    elif client=='gemini-cli':
        server.update({'includeTools':list(SHARED_TOOLS if shared else READ_TOOLS),'trust':False})
    elif client=='deepseek-harness':
        # Individual local server fields for Settings -> custom MCP server.
        return {'serverName':'sun','transport':'stdio',**server}
    elif client=='vscode':
        return {'servers':{'sun':{'type':'stdio',**server}}}
    return {'mcpServers':{'sun':server}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('client', choices=CLIENTS)
    p.add_argument('--runtime-port',type=int)
    p.add_argument('--runtime-token-file')
    args=p.parse_args()
    try:
        result=config(args.client,runtime_port=args.runtime_port,runtime_token_file=args.runtime_token_file)
    except ValueError as exc:
        p.error(str(exc))
    print(result if isinstance(result,str) else json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()

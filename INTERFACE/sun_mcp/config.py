"""Print client-specific read-only configuration using this computer's actual paths."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
READ_TOOLS=('sun_describe','sun_status','sun_memory','sun_projection','sun_inspect_scenario')
CLIENTS=('copilot-repo','codex','claude-code','claude-desktop','gemini-cli','antigravity','deepseek-harness','vscode')

def config(client, *, executable=None, root=ROOT):
    """Return only data for an operator to review/paste; never modify settings."""
    if client not in CLIENTS:
        raise ValueError('Unsupported client')
    if client=='copilot-repo':
        return {'mcpServers':{'sun':{'type':'local','command':'python3','args':['-m','INTERFACE.sun_mcp'],'tools':list(READ_TOOLS)}}}
    command=str(Path(executable or sys.executable).absolute())
    launch=str(Path(root).absolute()/'INTERFACE/sun_mcp/launch.py')
    server={'command':command,'args':[launch]}
    if client=='codex':
        # JSON string escaping is also valid for TOML basic strings with these paths.
        return '[mcp_servers.sun]\ncommand = '+json.dumps(command,ensure_ascii=False)+'\nargs = '+json.dumps([launch],ensure_ascii=False)+'\n'
    if client=='claude-code':
        server={'type':'stdio',**server}
    elif client=='gemini-cli':
        server.update({'includeTools':list(READ_TOOLS),'trust':False})
    elif client=='deepseek-harness':
        # Individual local server fields for Settings -> custom MCP server.
        return {'serverName':'sun','transport':'stdio',**server}
    elif client=='vscode':
        return {'servers':{'sun':{'type':'stdio',**server}}}
    return {'mcpServers':{'sun':server}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('client', choices=CLIENTS)
    args=p.parse_args()
    result=config(args.client)
    print(result if isinstance(result,str) else json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()

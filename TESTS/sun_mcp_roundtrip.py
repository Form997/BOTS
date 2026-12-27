"""Real client/server MCP stdio acceptance using official SDK."""
import asyncio
import json
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from http.server import HTTPServer
from threading import Thread
from urllib.request import urlopen
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[1]
READ={'sun_describe','sun_status','sun_memory','sun_projection','sun_inspect_scenario'}


async def value(session, name, args=None):
    result=await session.call_tool(name,args or {})
    assert not result.isError, (name,result.content)
    if result.structuredContent is not None:
        return result.structuredContent
    return json.loads(result.content[0].text)


async def run(interactive):
    params=StdioServerParameters(command=sys.executable,args=['-m','INTERFACE.sun_mcp']+(['--interactive'] if interactive else []),cwd=ROOT)
    async with stdio_client(params) as (r,w):
        async with ClientSession(r,w) as session:
            init=await session.initialize()
            assert init.serverInfo.name=='HAI DAT Sun'
            listed={t.name:t for t in (await session.list_tools()).tools}
            expected=READ | ({'sun_receive_signal','sun_stop'} if interactive else set())
            assert set(listed)==expected
            assert all(listed[n].annotations.readOnlyHint is True and listed[n].annotations.openWorldHint is False for n in READ)
            status=await value(session,'sun_status')
            projection=await value(session,'sun_projection')
            assert projection['trace_sha256']==status['trace_sha256']
            assert (await value(session,'sun_describe'))['can_receive_signal']==interactive
            if not interactive:
                assert status['task']['phase']=='completed'
                assert len((await value(session,'sun_memory'))['records'])==2
                trial=await value(session,'sun_inspect_scenario',{'scenario':'unknown'})
                assert trial['final']['task']['phase']=='timed_out'
                assert (await value(session,'sun_status'))==status
                failed=await session.call_tool('sun_receive_signal',{'expected_trace_sha256':status['trace_sha256']})
                assert failed.isError
            else:
                assert listed['sun_receive_signal'].annotations.readOnlyHint is False
                assert status['life']['tick']==0
                result=await value(session,'sun_receive_signal',{'expected_trace_sha256':status['trace_sha256'],'warmth':90,'greeting':1,'food_near':1,'water_near':1})
                assert result['status']['life']['states']['familiar']==3
                assert result['status']['entity_id']==status['entity_id']
                assert len((await value(session,'sun_memory'))['records'])==1
                stale=await session.call_tool('sun_receive_signal',{'expected_trace_sha256':status['trace_sha256'],'warmth':50})
                assert stale.isError
                invalid=await session.call_tool('sun_receive_signal',{'expected_trace_sha256':result['status']['trace_sha256'],'warmth':True})
                assert invalid.isError
                assert (await value(session,'sun_status'))['life']['tick']==1
                stop=await value(session,'sun_stop',{'expected_trace_sha256':result['status']['trace_sha256']})
                assert stop['projection']['stopped'] and stop['projection']['task_phase']=='stopped'
                fail=await session.call_tool('sun_receive_signal',{'expected_trace_sha256':stop['projection']['trace_sha256'],'warmth':50})
                assert fail.isError
            print('MCP',init.protocolVersion,'interactive' if interactive else 'readonly','passed')


async def test_portable_launcher():
    # The actual desktop profile starts in another working directory.
    from INTERFACE.sun_mcp.config import config
    launch=config('claude-desktop')['mcpServers']['sun']
    with TemporaryDirectory() as cwd:
        params=StdioServerParameters(command=launch['command'],args=launch['args'],cwd=cwd)
        async with stdio_client(params) as (r,w):
            async with ClientSession(r,w) as session:
                await session.initialize()
                assert set(t.name for t in (await session.list_tools()).tools)==READ
                result=await value(session,'sun_status')
                assert result['task']['phase']=='completed'
        print('Absolute-path desktop launch passed')


async def test_shared_environment():
    """Actual scheduled DCL ticks, restart, two MCP clients, same browser revision."""
    from INTERFACE.sun_runtime.session import PersistentSun
    from INTERFACE.sun_runtime.access import prepare_token
    from INTERFACE.sun_dashboard.__main__ import Handler
    from INTERFACE.sun_mcp.config import config, SHARED_TOOLS

    async def wait_for(sun, predicate):
        deadline=asyncio.get_running_loop().time()+30
        while not predicate(sun.status()):
            assert asyncio.get_running_loop().time()<deadline, sun.status()
            await asyncio.sleep(.05)

    with TemporaryDirectory() as tmp:
        db=Path(tmp)/'sun.sqlite'
        tokenfile=Path(tmp)/'mcp.token'
        owner=PersistentSun(db,1,'recovery')
        try:
            entity=owner.entity_id
            owner.start_clock()
            await wait_for(owner,lambda s:s['life']['tick']>=9)
        finally:
            owner.close()
        revision=owner.trace['sha256']
        owner=PersistentSun(db,1,'recovery')
        try:
            assert owner.entity_id==entity and owner.trace['sha256']==revision
            owner.start_clock()
            await wait_for(owner,lambda s:s['task']['phase']=='completed')
        finally:
            owner.close()
        # Reopen with a long interval to compare a single committed revision.
        owner=PersistentSun(db,60,'recovery')
        assert [r['receipt']['value'] for r in owner.memory()['records']]==[90,50]
        owner.start_clock()
        with HTTPServer(('127.0.0.1',0),Handler) as http:
            http.sun_session=owner
            http.mcp_token=prepare_token(tokenfile)
            thread=Thread(target=http.serve_forever,daemon=True)
            thread.start()
            port=http.server_address[1]
            try:
                with urlopen(f'http://127.0.0.1:{port}/api/runtime/status',timeout=5) as response:
                    browser=json.load(response)
                assert browser['status']['entity_id']==entity
                for client in ('claude-desktop','gemini-cli'):
                    launch=config(client,runtime_port=port,runtime_token_file=tokenfile)['mcpServers']['sun']
                    params=StdioServerParameters(command=launch['command'],args=launch['args'],cwd=tmp)
                    async with stdio_client(params) as (r,w):
                        async with ClientSession(r,w) as session:
                            await session.initialize()
                            tools=(await session.list_tools()).tools
                            assert {t.name for t in tools}==set(SHARED_TOOLS)
                            assert all(t.annotations.readOnlyHint and t.annotations.openWorldHint is False for t in tools)
                            snap=await value(session,'sun_snapshot')
                            assert snap['status']==browser['status']
                            assert snap['projection']==browser['projection']
                            assert snap['memory']['entity_id']==entity
                            assert [m['receipt']['value'] for m in snap['memory']['records']]==[90,50]
                            assert (await value(session,'sun_describe'))['identity_scope']=='dedicated_local_vault'
                            failed=await session.call_tool('sun_stop',{'expected_trace_sha256':snap['status']['trace_sha256']})
                            assert failed.isError
            finally:
                http.shutdown()
                thread.join(timeout=5)
                owner.close()
        # No fallback identity after the owner disconnects.
        params=StdioServerParameters(command=sys.executable,
            args=['-m','INTERFACE.sun_mcp','--runtime-port',str(port),'--runtime-token-file',str(tokenfile)],cwd=ROOT)
        async with stdio_client(params) as (r,w):
            async with ClientSession(r,w) as session:
                await session.initialize()
                fail=await session.call_tool('sun_snapshot',{})
                assert fail.isError
        print('Shared environment: actual clock, restart, verified receipts, two MCP clients + browser at one revision, fail closed passed.')


async def main():
    await run(False)
    await run(True)
    await test_portable_launcher()
    await test_shared_environment()


if __name__=='__main__':
    asyncio.run(main())

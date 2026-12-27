"""Loopback-only reference dashboard; no real sensors or external actions."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import argparse
import json
import hashlib

from .export import ROOT, SCENARIOS, run_scenario
from .dialogue import INTENTS, respond
from INTERFACE.sun_mcp.session import SunSession
from DCL.life import LifeError
from INTERFACE.sun_runtime.session import PersistentSun
from INTERFACE.sun_runtime.environment import FEEDS
from INTERFACE.sun_runtime.access import prepare_token, authorized

STATIC = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/index.html': ('index.html', 'text/html; charset=utf-8'),
    '/INTERFACE/sun_dashboard/style.css': ('INTERFACE/sun_dashboard/style.css', 'text/css; charset=utf-8'),
    '/INTERFACE/sun_dashboard/app.js': ('INTERFACE/sun_dashboard/app.js', 'text/javascript; charset=utf-8'),
    '/INTERFACE/sun_dashboard/meet.js': ('INTERFACE/sun_dashboard/meet.js', 'text/javascript; charset=utf-8'),
    '/INTERFACE/sun_dashboard/voice-sample.mp3': ('INTERFACE/sun_dashboard/voice-sample.mp3', 'audio/mpeg'),
    '/INTERFACE/sun_dashboard/sun-portrait.webp': ('INTERFACE/sun_dashboard/sun-portrait.webp', 'image/webp'),
    '/INTERFACE/sun_dashboard/fixture.json': ('INTERFACE/sun_dashboard/fixture.json', 'application/json; charset=utf-8'),
}


class Handler(BaseHTTPRequestHandler):
    timeout = 5
    def send_bytes(self, status, content, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, obj):
        self.send_bytes(status, json.dumps(obj, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

    def allowed_host(self):
        port = self.server.server_address[1]
        return self.headers.get('Host') in (f'localhost:{port}', f'127.0.0.1:{port}')

    def dialogue_result(self,result):
        voice=getattr(self.server,'sun_voice',None)
        token=hashlib.sha256((result['status']['trace_sha256']+result['reply']).encode('utf-8')).hexdigest()
        self.server.last_reply=(token,result['reply'])
        result['speech_token']=token
        result['voice']=voice.label if voice is not None else None
        return self.send_json(200,result)

    def do_GET(self):
        if not self.allowed_host():
            return self.send_json(403, {'error':'Host not allowed'})
        if self.path == '/api/status':
            return self.send_json(200, {'mode':'local-sun-vm','dialogue':getattr(self.server, 'sun_session', None) is not None})
        if self.path == '/api/runtime/mcp':
            session = getattr(self.server, 'sun_session', None)
            token = getattr(self.server, 'mcp_token', None)
            if not isinstance(session, PersistentSun) or not authorized(self.headers.get('Authorization'), token):
                return self.send_json(403, {'error':'Private runtime read capability required'})
            try:
                return self.send_json(200, session.snapshot())
            except LifeError:
                return self.send_json(409, {'error':'Runtime snapshot verification failed'})
        if self.path == '/api/runtime/status':
            session = getattr(self.server, 'sun_session', None)
            if not isinstance(session, PersistentSun):
                return self.send_json(403, {'error':'Persistent runtime not enabled'})
            with session.lock:
                return self.send_json(200, {'status':session.status(),'projection':session.projection()})
        if self.path == '/api/dialogue/status':
            session=getattr(self.server,'sun_session',None)
            if session is None:
                return self.send_json(403, {'error':'Interactive mode not enabled'})
            with session.lock:
                return self.dialogue_result(respond(session,'status'))
        if self.path not in STATIC:
            return self.send_json(404, {'error':'Unknown route'})
        name, content_type = STATIC[self.path]
        return self.send_bytes(200, (ROOT / name).read_bytes(), content_type)

    def do_POST(self):
        if not self.allowed_host():
            return self.send_json(403, {'error':'Host not allowed'})
        if self.path not in ('/api/run','/api/dialogue','/api/dialogue/speak'):
            return self.send_json(404, {'error':'Unknown route'})
        port = self.server.server_address[1]
        if self.headers.get('Origin') not in (f'http://localhost:{port}', f'http://127.0.0.1:{port}'):
            return self.send_json(403, {'error':'Same-origin browser only'})
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 1 <= length <= 256 or self.headers.get('Content-Type') != 'application/json':
                raise ValueError('Invalid body')
            raw = json.loads(self.rfile.read(length))
            if not isinstance(raw,dict):
                raise ValueError('Unsupported request')
            if self.path=='/api/run':
                if set(raw)!={'scenario'} or raw['scenario'] not in SCENARIOS:
                    raise ValueError('Unsupported scenario')
            elif self.path=='/api/dialogue/speak':
                if set(raw)!={'speech_token'} or not isinstance(raw['speech_token'],str):
                    raise ValueError('Invalid speech request')
            elif not set(raw)<={'intent','expected_trace_sha256'} or raw.get('intent') not in INTENTS:
                raise ValueError('Unsupported dialogue intent')
        except (ValueError, TypeError, UnicodeError):
            return self.send_json(400, {'error':'Invalid synthetic scenario request'})
        try:
            if self.path=='/api/run':
                return self.send_json(200, run_scenario(raw['scenario']))
            session=getattr(self.server,'sun_session',None)
            if session is None:
                return self.send_json(403, {'error':'Interactive mode not enabled'})
            if self.path=='/api/dialogue/speak':
                voice=getattr(self.server,'sun_voice',None)
                last=getattr(self.server,'last_reply',None)
                if voice is None or last is None:
                    return self.send_json(403, {'error':'Local speech not enabled'})
                if raw['speech_token']!=last[0]:
                    return self.send_json(409, {'error':'Stale speech token'})
                return self.send_bytes(200,voice.render(last[1]),'audio/wav')
            with session.lock:
                return self.dialogue_result(respond(session,raw['intent'],raw.get('expected_trace_sha256')))
        except LifeError as e:
            return self.send_json(409, {'error':str(e)})
        except Exception:
            return self.send_json(500, {'error':'VM run or verification failed'})


def serve(port=8765, interactive=False, voice_model_dir=None, voice_profile=None, state_db=None, tick_seconds=None, environment="unknown", mcp_token_file=None):
    if (environment != "unknown" or mcp_token_file) and not state_db:
        raise ValueError("Environment and private MCP require persistent state.")
    if state_db and not interactive:
        raise ValueError("Persistent state requires explicit --interactive")
    if tick_seconds is not None and not state_db:
        raise ValueError("Clock requires an explicit persistent state database")
    if voice_profile and not voice_model_dir:
        raise ValueError("Voice profile requires a local model directory")
    if voice_model_dir and not interactive:
        raise ValueError('Voice requires explicit --interactive mode')
    voice=None
    if voice_model_dir:
        from .voice import LocalVoice
        voice=LocalVoice(voice_model_dir,voice_profile) if voice_profile else LocalVoice(voice_model_dir)
    session=(PersistentSun(state_db, tick_seconds if tick_seconds is not None else 60, environment)
             if state_db else SunSession(interactive=True) if interactive else None)
    try:
        with HTTPServer(('127.0.0.1', port), Handler) as server:
            server.sun_session=session
            server.sun_voice=voice
            server.mcp_token=prepare_token(mcp_token_file) if mcp_token_file else None
            server.timeout=3
            if isinstance(session, PersistentSun):
                session.start_clock()
            print(f'Sun local dashboard: http://127.0.0.1:{server.server_address[1]}/', flush=True)
            server.serve_forever()
    finally:
        if session is not None: session.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--interactive',action='store_true',help='Explicit local synthetic dialogue session; no external action.')
    parser.add_argument('--voice-model-dir',help='Optional local ONNX model directory, no network API.')
    parser.add_argument("--voice-profile",help="Optional local preset profile (synthetic Vietnamese Southern male only).")
    parser.add_argument('--state-db',help='Dedicated private SQLite state file; enables persistent clock, explicit --interactive required.')
    parser.add_argument('--tick-seconds',type=int,help='Local clock interval 1..3600 seconds; default 60. No offline catchup.')
    parser.add_argument("--environment",choices=FEEDS,default="unknown",help="Explicit synthetic clock feed (default unknown); no physical sensor.")
    parser.add_argument("--mcp-token-file",help="Optional private read capability file; create if absent, never print token.")
    args = parser.parse_args()
    try:
        serve(args.port,args.interactive,args.voice_model_dir,args.voice_profile,args.state_db,args.tick_seconds,args.environment,args.mcp_token_file)
    except KeyboardInterrupt:
        pass
    except (LifeError, ValueError, OSError) as error:
        parser.exit(1, f"Sun runtime refused: {error}\n")

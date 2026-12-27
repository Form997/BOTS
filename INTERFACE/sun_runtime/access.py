"""Private loopback read capability for the existing runtime.

No network service on public interfaces, no redirects, no ambient proxy, no
token in CLI arguments or logs. Token files are owned by the local operator.
"""
from pathlib import Path
import hmac
import json
import os
import re
import secrets
import stat
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import URLError
from threading import RLock

from DCL.life import LifeError

TOKEN_PATTERN = re.compile(r'^[0-9a-f]{64}$')
MAX_RESPONSE = 256 * 1024


def read_token(path):
    p = Path(path).expanduser().resolve()
    if not p.is_file() or (os.name != 'nt' and p.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise LifeError('Token file must be private and readable by its owner.')
    with p.open('rb') as stream:
        raw = stream.read(66)
    try:
        token = raw.decode('ascii').rstrip('\n')
    except UnicodeError as exc:
        raise LifeError('Invalid runtime token file.') from exc
    if not TOKEN_PATTERN.fullmatch(token) or raw not in (token.encode('ascii'), (token+'\n').encode('ascii')):
        raise LifeError('Invalid runtime token file.')
    return token


def prepare_token(path):
    p = Path(path).expanduser().resolve()
    if not p.exists():
        try:
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return read_token(p)
        with os.fdopen(fd, 'w', encoding='ascii', newline='\n') as stream:
            stream.write(secrets.token_hex(32)+'\n')
    return read_token(p)


def authorized(header, token):
    if not isinstance(header, str) or not isinstance(token, str):
        return False
    try:
        return hmac.compare_digest(header.encode('ascii'), ('Bearer '+token).encode('ascii'))
    except UnicodeError:
        return False


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RuntimeReader:
    """MCP adapter reads the single owner instead of creating a new Sun."""
    interactive = False

    def __init__(self, port, token_file):
        if type(port) is not int or not 1 <= port <= 65535:
            raise LifeError('A valid local runtime port is required.')
        self.url = f'http://127.0.0.1:{port}/api/runtime/mcp'
        self.token = read_token(token_file)  # pin capability for this client process
        self.lock = RLock()
        self.identity = None
        self.revision = None
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def snapshot(self):
        with self.lock:
            return self._snapshot()

    def _snapshot(self):
        request = Request(self.url, headers={'Authorization': 'Bearer '+self.token,
                                            'Accept':'application/json'})
        try:
            with self.opener.open(request, timeout=5) as reply:
                if reply.headers.get_content_type() != 'application/json':
                    raise LifeError('Invalid runtime content type.')
                raw = reply.read(MAX_RESPONSE+1)
            if len(raw)>MAX_RESPONSE:
                raise LifeError('Runtime response exceeds budget.')
            data = json.loads(raw)
            status, projection, memory = data['status'], data['projection'], data['memory']
            seal=status['trace_sha256']
            if (data['format']!='sun-runtime-snapshot/0.1'
                    or status['mode']!='persistent-local-synthetic'
                    or status['identity_scope']!='dedicated_local_vault'
                    or status['source']!='synthetic_environment'
                    or memory['source']!='synthetic_environment'
                    or projection['source']!='synthetic_environment'
                    or status['entity_id']!=memory['entity_id']
                    or not TOKEN_PATTERN.fullmatch(seal)
                    or projection['trace_sha256']!=seal or memory['trace_sha256']!=seal
                    or projection['tick']!=status['life']['tick']
                    or memory['vault_verified'] is not True):
                raise LifeError('Inconsistent runtime snapshot.')
            identity=status['entity_id']
            frames=status['frames_used']
            if not isinstance(identity,str) or not identity or type(frames) is not int or frames<0:
                raise LifeError('Invalid runtime identity or revision.')
            if self.identity is not None and (identity!=self.identity or frames<self.revision[0]
                    or (frames==self.revision[0] and seal!=self.revision[1])):
                raise LifeError('Runtime identity or revision changed unexpectedly.')
            self.identity, self.revision = identity, (frames,seal)
            return data
        except (URLError, OSError, ValueError, KeyError, TypeError) as exc:
            raise LifeError('Private runtime unavailable or invalid; no fallback identity.') from exc

    def status(self):
        return self.snapshot()['status']

    def memory(self):
        return self.snapshot()['memory']

    def projection(self):
        return self.snapshot()['projection']

    def close(self):
        pass

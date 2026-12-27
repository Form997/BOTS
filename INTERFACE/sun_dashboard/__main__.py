"""Loopback-only reference dashboard; no real sensors or external actions."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import argparse
import json

from .export import ROOT, SCENARIOS, run_scenario

STATIC = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/index.html': ('index.html', 'text/html; charset=utf-8'),
    '/INTERFACE/sun_dashboard/style.css': ('INTERFACE/sun_dashboard/style.css', 'text/css; charset=utf-8'),
    '/INTERFACE/sun_dashboard/app.js': ('INTERFACE/sun_dashboard/app.js', 'text/javascript; charset=utf-8'),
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
        self.send_header('Content-Security-Policy', "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, obj):
        self.send_bytes(status, json.dumps(obj, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

    def allowed_host(self):
        port = self.server.server_address[1]
        return self.headers.get('Host') in (f'localhost:{port}', f'127.0.0.1:{port}')

    def do_GET(self):
        if not self.allowed_host():
            return self.send_json(403, {'error':'Host not allowed'})
        if self.path == '/api/status':
            return self.send_json(200, {'mode':'local-sun-vm'})
        if self.path not in STATIC:
            return self.send_json(404, {'error':'Unknown route'})
        name, content_type = STATIC[self.path]
        return self.send_bytes(200, (ROOT / name).read_bytes(), content_type)

    def do_POST(self):
        if not self.allowed_host():
            return self.send_json(403, {'error':'Host not allowed'})
        if self.path != '/api/run':
            return self.send_json(404, {'error':'Unknown route'})
        port = self.server.server_address[1]
        if self.headers.get('Origin') not in (f'http://localhost:{port}', f'http://127.0.0.1:{port}'):
            return self.send_json(403, {'error':'Same-origin browser only'})
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 1 <= length <= 256 or self.headers.get('Content-Type') != 'application/json':
                raise ValueError('Invalid body')
            raw = json.loads(self.rfile.read(length))
            if not isinstance(raw, dict) or set(raw) != {'scenario'} or raw['scenario'] not in SCENARIOS:
                raise ValueError('Unsupported scenario')
        except (ValueError, TypeError, UnicodeError):
            return self.send_json(400, {'error':'Invalid synthetic scenario request'})
        try:
            return self.send_json(200, run_scenario(raw['scenario']))
        except Exception:
            return self.send_json(500, {'error':'VM run or verification failed'})


def serve(port=8765):
    with HTTPServer(('127.0.0.1', port), Handler) as server:
        server.timeout = 3
        print(f'Sun local dashboard: http://127.0.0.1:{server.server_address[1]}/', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    serve(args.port)

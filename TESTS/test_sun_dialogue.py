"""Require human-readable replies backed by an actual bounded Sun session."""
import io
import json
import threading
import unittest
import wave
from http.server import HTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from DCL.life import LifeError
from INTERFACE.sun_mcp.session import SunSession
from INTERFACE.sun_dashboard.dialogue import respond
from INTERFACE.sun_dashboard.__main__ import Handler


class SunDialogueTests(unittest.TestCase):
    def test_real_signal_reply_and_stop(self):
        s=SunSession(True)
        self.addCleanup(s.close)
        first=respond(s,'status')
        result=respond(s,'hello',first['status']['trace_sha256'])
        self.assertIn('lời chào',result['reply'])
        self.assertIn('acknowledge_greeting',result['events'])
        self.assertEqual(result['status']['life']['states']['familiar'],3)
        self.assertEqual(result['status']['life']['tick'],1)
        self.assertEqual(result['status']['entity_id'],first['status']['entity_id'])
        with self.assertRaises(LifeError):
            respond(s,'hello',first['status']['trace_sha256'])
        self.assertEqual(s.status(),result['status'])
        before=respond(s,'mission')
        self.assertEqual(before['status'],result['status'])
        stop=respond(s,'stop',result['status']['trace_sha256'])
        self.assertTrue(stop['projection']['stopped'])
        with self.assertRaises(LifeError):
            respond(s,'mild',stop['status']['trace_sha256'])

    def test_http_same_origin_and_speech_bound_to_last_reply(self):
        class StubVoice:
            label='Audio test double, NOT actual voice model'
            def __init__(self): self.texts=[]
            def render(self,text):
                self.texts.append(text)
                buffer=io.BytesIO()
                with wave.open(buffer,'wb') as w:
                    w.setparams((1,2,24000,4,'NONE','not compressed'))
                    w.writeframes(b'\0'*8)
                return buffer.getvalue()
        with HTTPServer(('127.0.0.1',0),Handler) as server:
            session=SunSession(True)
            self.addCleanup(session.close)
            server.sun_session=session
            server.sun_voice=StubVoice()
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            url=f'http://127.0.0.1:{server.server_address[1]}'
            def get(path):
                with urlopen(url+path, timeout=5) as r:return json.load(r)
            def post(path, body, origin=url):
                q=Request(url+path,data=json.dumps(body).encode(), headers={'Content-Type':'application/json','Origin':origin})
                return urlopen(q,timeout=5)
            try:
                self.assertTrue(get('/api/status')['dialogue'])
                old=get('/api/dialogue/status')
                with self.assertRaises(HTTPError) as e:
                    post('/api/dialogue',{'intent':'hello','expected_trace_sha256':old['status']['trace_sha256']},origin='https://example.com')
                self.assertEqual(e.exception.code,403)
                with post('/api/dialogue',{'intent':'hello','expected_trace_sha256':old['status']['trace_sha256']}) as response:
                    result=json.load(response)
                with self.assertRaises(HTTPError) as e:
                    post('/api/dialogue/speak',{'speech_token':old['speech_token']})
                self.assertEqual(e.exception.code,409)
                with self.assertRaises(HTTPError) as e:
                    post('/api/dialogue/speak',{'speech_token':result['speech_token'],'text':'not allowed'})
                self.assertEqual(e.exception.code,400)
                with post('/api/dialogue/speak',{'speech_token':result['speech_token']}) as response:
                    self.assertEqual(response.headers['Content-Type'],'audio/wav')
                    self.assertEqual(response.read()[:4],b'RIFF')
                self.assertEqual(server.sun_voice.texts,[result['reply']])
            finally:
                server.shutdown()
                thread.join(timeout=3)

if __name__=='__main__':
    unittest.main()

"""Local portrait path and fail-closed optional renderer regression tests."""
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from INTERFACE.avatar_bridge import create_bridge_server
from INTERFACE.portrait_video import PortraitController, PortraitConfig

ROOT = Path(__file__).resolve().parents[1]


class PortraitVideoTests(unittest.TestCase):
    def test_disabled_default_and_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"DOTS_PORTRAIT_ENABLE": "0"}):
            c = PortraitController(ROOT / "INTERFACE/portrait_studio/portrait.jpg", Path(tmp))
            self.assertEqual(c.status()["mode"], "still_portrait")
            self.assertFalse(c.status()["configured"])
            for txt in ("", "x" * 241, 42, "Xin chào."):
                with self.assertRaises(ValueError):
                    c.start(txt)
            c.stop(emergency=True)
            self.assertTrue(c.status()["stopped"])
            self.assertIsNone(c.video_path("a" * 32))
            c.resume()
            self.assertFalse(c.status()["stopped"])

    def test_renderer_environment_is_explicit_and_missing_weights_never_starts(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "DOTS_PORTRAIT_ENABLE":"1", "DOTS_PORTRAIT_PYTHON":tmp+"/missing",
            "DOTS_PORTRAIT_ENGINE":tmp, "DOTS_PORTRAIT_VOICE":tmp+"/voice.onnx"}):
            self.assertFalse(PortraitConfig.from_env().ready())
            c = PortraitController(ROOT / "INTERFACE/portrait_studio/portrait.jpg", Path(tmp))
            with self.assertRaisesRegex(ValueError,"Chưa cấu hình"):
                c.start("Xin chào.")
            self.assertIsNone(c.worker)

    def test_loopback_http_portrait_chat_and_stop(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"DOTS_PORTRAIT_ENABLE":"0"}):
            server, rt = create_bridge_server(port=0,db_path=Path(tmp)/"m.sqlite")
            thread = threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            url=f"http://127.0.0.1:{server.server_address[1]}"
            def get(path):
                with urlopen(url+path,timeout=5) as r:return r.read()
            def post(path,body,origin=None):
                headers={"Content-Type":"application/json"}
                if origin:headers["Origin"]=origin
                req=Request(url+path,data=json.dumps(body).encode(),headers=headers,method="POST")
                with urlopen(req,timeout=5) as r:return json.load(r)
            try:
                html=get("/").decode()
                self.assertIn("Nhân vật video",html)
                self.assertNotIn("GLTFLoader",html)
                self.assertIn("GLTFLoader",get("/studio-3d/").decode())
                self.assertTrue(get("/portrait/portrait.jpg").startswith(b"\xff\xd8"))
                stat=json.loads(get("/api/portrait/status"))
                self.assertFalse(stat["configured"])
                self.assertTrue(stat["demo_available"])
                req=Request(url+"/portrait/demo.mp4",headers={"Range":"bytes=0-31"})
                with urlopen(req,timeout=5) as r:
                    self.assertEqual(r.status,206)
                    self.assertEqual(len(r.read()),32)
                self.assertIn(b"ftyp",get("/portrait/demo.mp4")[:32])
                with self.assertRaises(HTTPError) as blocked:
                    post("/api/portrait/render",{"text":"Xin chào."},"https://example.org")
                self.assertEqual(blocked.exception.code,403)
                self.assertTrue(post("/api/chat",{"message":"Xin chào","lang":"vi-VN"})["ok"])
                with self.assertRaises(HTTPError):
                    post("/api/portrait/render",{"text":"Xin chào."})
                self.assertTrue(post("/api/emergency-stop",{"reason":"Test"})["state"]["emergency_stopped"])
                self.assertTrue(json.loads(get("/api/portrait/status"))["stopped"])
                self.assertFalse(post("/api/reboot",{})["state"]["emergency_stopped"])
                self.assertFalse(json.loads(get("/api/portrait/status"))["stopped"])
                with self.assertRaises(HTTPError) as e:
                    get("/portrait/output/"+"a"*32+".mp4")
                self.assertEqual(e.exception.code,404)
            finally:
                server.shutdown();server.server_close();rt.close();thread.join(timeout=2)

    def test_public_host_rejected(self):
        with self.assertRaises(ValueError):
            create_bridge_server(host="0.0.0.0",port=0)

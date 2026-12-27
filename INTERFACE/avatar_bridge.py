"""HAI DAT DOTS — Local Live Bridge connecting 3D/VR Avatar Studio UI to DCVM/2.0 & SQLite.

Binds strictly to 127.0.0.1 (loopback only) with zero third-party dependencies.
Run: python INTERFACE/avatar_bridge.py
Then open: http://127.0.0.1:8765/
"""

from __future__ import annotations

import json
import re
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from CORE.manager_console import ManagerGovernanceConsole
from DCL.dcl_build import build_workspace, load_manifest_artifacts
from DCL.dcl_lang import pack_mesh_bundle
from MODEL_GATEWAY.cognitive_chat import CognitiveChatEngine
from INTERFACE.portrait_video import PortraitController, MAX_VIDEO_BYTES

PORTRAIT_DIR = _REPO_ROOT / "INTERFACE" / "portrait_studio"
STUDIO_HTML = _REPO_ROOT / "INTERFACE" / "avatar_studio" / "index.html"
MODELS_DIR = _REPO_ROOT / "INTERFACE" / "avatar_studio" / "models"
_ALLOWED_MODEL_EXTS = {".glb", ".gltf", ".vrm", ".jpg", ".jpeg", ".png"}


class LiveBridgeRuntime:
    """Holds the live ManagerGovernanceConsole booted from the 24-unit `.dcogm` bundle."""

    def __init__(self, *, repo_root: Path = _REPO_ROOT, db_path: Optional[Path] = None) -> None:
        self.repo_root = repo_root
        self.build_dir = repo_root / "build"
        self.db_path = db_path or (self.build_dir / "dots_live.sqlite")
        self.bundle_path = self.build_dir / "dots.dcogm"
        self.portrait = PortraitController(PORTRAIT_DIR / "portrait.jpg", self.build_dir)
        self.console: Optional[ManagerGovernanceConsole] = None
        self.chat_engine: Optional[CognitiveChatEngine] = None
        self.boot()

    def boot(self) -> None:
        if self.console is not None:
            self.console.close()
        dcb_dir = self.build_dir / "dcb"
        manifest = build_workspace(repo_root=self.repo_root, out_dir=dcb_dir, verify_on_vm=False)
        blobs = load_manifest_artifacts(dcb_dir, manifest)
        self.bundle_path.parent.mkdir(parents=True, exist_ok=True)
        self.bundle_path.write_bytes(pack_mesh_bundle(blobs))

        self.console = ManagerGovernanceConsole(db_path=self.db_path)
        self.console.boot_bundle(self.bundle_path)
        self.chat_engine = CognitiveChatEngine(self.console)

    def close(self) -> None:
        self.portrait.stop(emergency=True)
        if self.console is not None:
            self.console.close()
            self.console = None

    def snapshot_state(self) -> Dict[str, Any]:
        assert self.console is not None
        rep = self.console.last_mesh_report
        proposals = [
            {
                "goal_id": p.goal_id,
                "desired_outcome": p.desired_outcome,
                "risk_class": p.risk_class.value,
                "status": p.status.value,
                "evidence_count": len(p.evidence_claim_ids),
            }
            for p in self.console.list_proposals()
        ]
        commands = [
            {
                "command_id": c.command_id,
                "command_type": c.command_type,
                "target": c.target,
                "risk_class": c.risk_class.value,
                "approval_id": c.approval_id,
            }
            for c in self.console.list_staged_commands()
        ]
        recent_audit = [
            {
                "seq": r.sequence,
                "event_type": r.event_type,
                "actor_id": r.actor_id,
                "outcome": r.outcome,
            }
            for r in self.console.audit.records()[-12:]
        ]
        return {
            "mode": "DCVM_2.0_LIVE",  # Legacy client compatibility
            "dcl_version": "3.0.0",
            "runtime_profile": "development-local-first",
            "unit_count": len(rep.execution_order) if rep else 0,
            "total_ops": rep.total_instructions if rep else 0,
            "routes": len(rep.routed_messages) if rep else 0,
            "emergency_stopped": self.console.emergency_stopped,
            "audit_integrity": self.console.verify_audit_integrity(),
            "audit_count": len(self.console.audit.records()),
            "proposals": proposals,
            "commands": commands,
            "recent_audit": recent_audit,
        }


def create_bridge_server(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    repo_root: Path = _REPO_ROOT,
    db_path: Optional[Path] = None,
) -> tuple[ThreadingHTTPServer, LiveBridgeRuntime]:
    if host != "127.0.0.1":
        raise ValueError("Local avatar bridge may only bind to 127.0.0.1.")
    runtime = LiveBridgeRuntime(repo_root=repo_root, db_path=db_path)
    lock = threading.Lock()

    class BridgeHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # Keep stdout clean during tests & CLI usage.

        def _send_json(self, payload: Dict[str, Any], status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def _send_file(self, path: Path, ctype: str) -> None:
            if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_VIDEO_BYTES:
                self._send_json({"error": "File not available."}, HTTPStatus.NOT_FOUND)
                return
            data = path.read_bytes()
            start, end = 0, len(data) - 1
            header = self.headers.get("Range")
            if header:
                match = re.fullmatch(r"bytes=(\d+)-(\d*)", header)
                if not match:
                    self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    return
                start = int(match.group(1))
                end = min(end, int(match.group(2))) if match.group(2) else end
                if start > end:
                    self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    return
            self.send_response(HTTPStatus.PARTIAL_CONTENT if header else HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            if header:
                self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
            self.send_header("Content-Length", str(end-start+1))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data[start:end+1])

        def _portrait_request_allowed(self) -> bool:
            # Never permit a foreign web page to start a local inference job.
            expected = f"127.0.0.1:{self.server.server_address[1]}"
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin")
            valid_hosts = {expected, f"localhost:{self.server.server_address[1]}"}
            return host in valid_hosts and (origin is None or origin == "http://" + host) and self.headers.get("Content-Type", "").split(";")[0] == "application/json"

        def do_GET(self) -> None:  # noqa: N802
            if self.path in {"/", "/index.html", "/portrait/"}:
                html = (PORTRAIT_DIR / "index.html").read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(html)
                return
            if self.path == "/portrait/portrait.jpg":
                self._send_file(PORTRAIT_DIR / "portrait.jpg", "image/jpeg")
                return
            if self.path == "/api/portrait/status":
                with lock:
                    state = runtime.portrait.status()
                    state["demo_available"] = (PORTRAIT_DIR / "demo.mp4").is_file()
                    self._send_json(state)
                return
            if self.path == "/portrait/demo.mp4":
                self._send_file(PORTRAIT_DIR / "demo.mp4", "video/mp4")
                return
            match = re.fullmatch(r"/portrait/output/([0-9a-f]{32})\.mp4", self.path)
            if match:
                output = runtime.portrait.video_path(match.group(1))
                if output is not None:
                    self._send_file(output, "video/mp4")
                else:
                    self._send_json({"error": "Video not available."}, HTTPStatus.NOT_FOUND)
                return
            if self.path in {"/studio-3d", "/studio-3d/"}:
                html = STUDIO_HTML.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return
            if self.path == "/api/state":
                with lock:
                    self._send_json(runtime.snapshot_state())
                return
            if self.path == "/api/memories":
                with lock:
                    assert runtime.chat_engine is not None
                    self._send_json({"ok": True, "memories": runtime.chat_engine.list_dialogue_memories()})
                return
            if self.path in {"/api/body/policy", "/api/body/demo"}:
                # Only deterministic display-only fixtures. No user/device
                # telemetry, no sensors, no live physiological measurements.
                from dataclasses import asdict
                from INTERFACE.embodiment_simulator import demo_frames, load_dcl_limits
                if self.path == "/api/body/policy":
                    limits, digest = load_dcl_limits()
                    self._send_json({"ok": True, "authority": "display_only",
                                     "calibration": "engineering_simulation_not_biology",
                                     "policy_digest": digest, "limits": limits})
                else:
                    frames = demo_frames()
                    self._send_json({"ok": True, "origin": "simulated",
                                     "frames": [asdict(frame) for frame in frames]})
                return
            if self.path == "/api/models":
                MODELS_DIR.mkdir(parents=True, exist_ok=True)
                files = sorted(
                    p.name
                    for p in MODELS_DIR.iterdir()
                    if p.is_file() and p.suffix.lower() in {".glb", ".gltf", ".vrm"}
                )
                self._send_json({"ok": True, "models": files})
                return
            if self.path.startswith("/models/"):
                rel = self.path[len("/models/") :]
                # Strict single-segment filename validation prevents path traversal.
                if "/" in rel or "\\" in rel or ".." in rel or not rel:
                    self._send_json({"error": "Invalid model filename"}, HTTPStatus.BAD_REQUEST)
                    return
                target = (MODELS_DIR / rel).resolve()
                if (
                    target.parent != MODELS_DIR.resolve()
                    or not target.is_file()
                    or target.suffix.lower() not in _ALLOWED_MODEL_EXTS
                ):
                    self._send_json({"error": "Model not found"}, HTTPStatus.NOT_FOUND)
                    return
                data = target.read_bytes()
                ext = target.suffix.lower()
                ctype = (
                    "image/jpeg"
                    if ext in {".jpg", ".jpeg"}
                    else ("image/png" if ext == ".png" else "model/gltf-binary")
                )
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            assert runtime.console is not None
            try:
                if self.path in {"/api/portrait/render", "/api/portrait/cancel"}:
                    if not self._portrait_request_allowed():
                        self._send_json({"error": "Only same-origin local JSON requests are allowed."}, HTTPStatus.FORBIDDEN)
                        return
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 8192:
                        self._send_json({"error": "Invalid request size."}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                        return
                body = self._read_json()
                with lock:
                    if self.path == "/api/portrait/render":
                        if runtime.console.emergency_stopped:
                            raise ValueError("Manager emergency stop is active.")
                        self._send_json(runtime.portrait.start(body.get("text")))
                        return
                    if self.path == "/api/portrait/cancel":
                        self._send_json(runtime.portrait.stop())
                        return
                    if self.path == "/api/proposals/approve":
                        prop = runtime.console.approve_proposal(
                            body["goal_id"], reason=body.get("reason", "Approved in Avatar Studio")
                        )
                        self._send_json({"ok": True, "status": prop.status.value, "state": runtime.snapshot_state()})
                        return
                    if self.path == "/api/proposals/reject":
                        prop = runtime.console.reject_proposal(
                            body["goal_id"], reason=body.get("reason", "Rejected in Avatar Studio")
                        )
                        self._send_json({"ok": True, "status": prop.status.value, "state": runtime.snapshot_state()})
                        return
                    if self.path == "/api/commands/execute":
                        out = runtime.console.authorize_and_execute_command(
                            body["command_id"],
                            lambda c: f"executed:{c.command_type}->{c.target}",
                        )
                        self._send_json(
                            {
                                "ok": out.executed,
                                "decision": out.decision.outcome.value,
                                "reason": out.decision.reason,
                                "state": runtime.snapshot_state(),
                            }
                        )
                        return
                    if self.path == "/api/emergency-stop":
                        runtime.portrait.stop(emergency=True)
                        runtime.console.emergency_stop(
                            reason=body.get("reason", "Emergency Stop pressed in Avatar Studio")
                        )
                        self._send_json({"ok": True, "state": runtime.snapshot_state()})
                        return
                    if self.path == "/api/reboot":
                        runtime.portrait.stop()
                        runtime.boot()
                        runtime.portrait.resume()
                        self._send_json({"ok": True, "state": runtime.snapshot_state()})
                        return
                    if self.path == "/api/chat":
                        assert runtime.chat_engine is not None
                        turn = runtime.chat_engine.process_message(
                            str(body.get("message", "")),
                            lang=str(body.get("lang", "vi-VN")),
                        )
                        self._send_json(
                            {
                                "ok": True,
                                "turn": turn.to_dict(),
                                "memories": runtime.chat_engine.list_dialogue_memories(limit=12),
                                "state": runtime.snapshot_state(),
                            }
                        )
                        return
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)

    server = ThreadingHTTPServer((host, port), BridgeHandler)
    return server, runtime


def main() -> int:
    server, runtime = create_bridge_server(host="127.0.0.1", port=8765)
    print("HAI DAT DOTS Live Avatar Bridge running at http://127.0.0.1:8765/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Avatar Bridge...")
    finally:
        server.server_close()
        runtime.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

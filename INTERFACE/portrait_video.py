"""Optional local portrait renderer. Never uploads portrait, text, or audio.

Piper and SadTalker run as separate, explicitly configured local executables.
This adapter produces batch MP4 clips, NOT a real-time video call.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

MAX_TEXT = 240
MAX_VIDEO_BYTES = 32 * 1024 * 1024
MAX_AUDIO_SECONDS = 12.0
JOB_ID = re.compile(r"^[0-9a-f]{32}$")


@dataclass(frozen=True)
class PortraitConfig:
    python: Path
    engine: Path
    voice: Path
    cpu: bool = True

    @classmethod
    def from_env(cls):
        if os.environ.get("DOTS_PORTRAIT_ENABLE") != "1":
            return None
        names = ("DOTS_PORTRAIT_PYTHON", "DOTS_PORTRAIT_ENGINE", "DOTS_PORTRAIT_VOICE")
        if not all(os.environ.get(k) for k in names):
            return None
        # Preserve venv executable symlink: resolving it would invoke the
        # base interpreter and lose the installed local engine packages.
        return cls(Path(os.environ[names[0]]).expanduser().absolute(),
                   Path(os.environ[names[1]]).expanduser().resolve(),
                   Path(os.environ[names[2]]).expanduser().resolve(),
                   cpu=os.environ.get("DOTS_PORTRAIT_GPU") != "1")

    def ready(self):
        required = (
            self.python, self.engine / "inference.py", self.voice,
            Path(str(self.voice) + ".json"),
            self.engine / "checkpoints/SadTalker_V0.0.2_256.safetensors",
            self.engine / "checkpoints/mapping_00109-model.pth.tar",
            self.engine / "gfpgan/weights/alignment_WFLW_4HG.pth",
            self.engine / "gfpgan/weights/detection_Resnet50_Final.pth",
        )
        return all(p.is_file() and p.stat().st_size > 0 for p in required)


class PortraitController:
    def __init__(self, portrait: Path, build_dir: Path, config=None):
        self.portrait = portrait.resolve()
        self.root = build_dir / "portrait_jobs"
        self.root.mkdir(parents=True, exist_ok=True)
        self.config = config if config is not None else PortraitConfig.from_env()
        self.lock = threading.RLock()
        self.cancelled = threading.Event()
        self.proc = None
        self.worker = None
        self.job = None
        self.state = "idle"
        self.started = None
        self.seconds = 0.0
        self.stopped = False
        self.message = ""

    def status(self):
        with self.lock:
            ready = bool(self.config and self.config.ready() and self.portrait.is_file())
            return {"ok": True, "configured": ready, "mode": "local_batch_video" if ready else "still_portrait",
                    "state": self.state, "job": self.job, "stopped": self.stopped,
                    "seconds": round(time.monotonic()-self.started, 1) if self.state == "rendering" and self.started else self.seconds,
                    "message": self.message,
                    "video_url": f"/portrait/output/{self.job}.mp4" if self.state == "ready" else None}

    def start(self, text):
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
            raise ValueError(f"Văn bản phải từ 1 đến {MAX_TEXT} ký tự.")
        with self.lock:
            if self.stopped:
                raise ValueError("Đang dừng khẩn cấp.")
            if not self.config or not self.config.ready():
                raise ValueError("Chưa cấu hình mô hình video cục bộ.")
            if self.worker and self.worker.is_alive():
                raise ValueError("Một đoạn video đang được dựng hoặc hủy.")
            self.cancelled = threading.Event()
            job = self.job = uuid.uuid4().hex
            self.state, self.started, self.message = "rendering", time.monotonic(), "Đang dựng theo lô, không phải thời gian thực."
            self.worker = threading.Thread(target=self._render, args=(job, text.strip(), self.cancelled), daemon=True)
            self.worker.start()
            return self.status()

    def _run(self, args, cwd, cancelled, timeout, stdin=None):
        if cancelled.is_set():
            raise RuntimeError("cancelled")
        # Never inherit model gateway tokens or other application credentials
        # into optional third-party local executables.
        allow = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR",
                 "LD_LIBRARY_PATH", "CUDA_VISIBLE_DEVICES", "LANG", "LC_ALL"}
        env = {k: v for k, v in os.environ.items() if k.upper() in allow}
        home = self.root / ".local_runtime"
        home.mkdir(exist_ok=True)
        env.update(OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="2",
                   TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", PYTHONUTF8="1",
                   HOME=str(home), XDG_CACHE_HOME=str(home / "cache"),
                   MPLCONFIGDIR=str(home / "mpl"))
        # No model downloads requested; required local weights checked above.
        with self.lock:
            if cancelled.is_set():
                raise RuntimeError("cancelled")
            self.proc = subprocess.Popen([str(a) for a in args], cwd=cwd, env=env,
                stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=(os.name != "nt"))
            proc = self.proc
        try:
            proc.communicate(input=stdin, timeout=timeout)
            if proc.returncode or cancelled.is_set():
                raise RuntimeError("renderer stopped or failed")
        except subprocess.TimeoutExpired:
            self._terminate(proc)
            proc.wait(timeout=10)
            raise RuntimeError("renderer timed out")
        finally:
            with self.lock:
                if self.proc is proc:
                    self.proc = None

    @staticmethod
    def _terminate(proc):
        if proc and proc.poll() is None:
            try:
                if os.name != "nt":
                    os.killpg(proc.pid, signal.SIGKILL)
                else:
                    proc.kill()
            except ProcessLookupError:
                pass

    def _render(self, job, text, cancelled):
        cfg = self.config
        assert cfg
        try:
            with tempfile.TemporaryDirectory(prefix="render-", dir=self.root) as tmp:
                work = Path(tmp)
                wav = work / "speech.wav"
                self._run([cfg.python, "-m", "piper_tts", "-m", cfg.voice, "-f", wav],
                          cfg.engine, cancelled, 90, stdin=(text+"\n").encode("utf-8"))
                import wave
                with wave.open(str(wav), "rb") as audio:
                    duration = audio.getnframes()/audio.getframerate()
                if not 0 < duration <= MAX_AUDIO_SECONDS:
                    raise ValueError("Đoạn nói vượt giới hạn 12 giây.")
                args = [cfg.python, cfg.engine / "inference.py", "--source_image", self.portrait,
                        "--driven_audio", wav, "--checkpoint_dir", cfg.engine / "checkpoints",
                        "--result_dir", work, "--result_name", "render.mp4", "--preprocess", "full",
                        "--still", "--size", "256", "--batch_size", "1"]
                if cfg.cpu:
                    args.append("--cpu")
                self._run(args, cfg.engine, cancelled, 900)
                raw = work / "render.mp4"
                if not raw.is_file() or not 0 < raw.stat().st_size <= MAX_VIDEO_BYTES:
                    raise RuntimeError("Không có video hợp lệ.")
                out = work / "web.mp4"
                # SadTalker may output MPEG-4 Part 2; transcode for web playback.
                self._run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-c:v", "libx264",
                           "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac",
                           "-movflags", "+faststart", out], cfg.engine, cancelled, 90)
                if not out.is_file() or not 0 < out.stat().st_size <= MAX_VIDEO_BYTES:
                    raise RuntimeError("Không có video hợp lệ.")
                info = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                    "stream=codec_type,codec_name:format=duration", "-of", "json", str(out)], timeout=15)
                probe = json.loads(info)
                stream_types = {s.get("codec_type") for s in probe.get("streams", [])}
                if not {"video", "audio"}.issubset(stream_types) or not 0 < float(probe["format"]["duration"]) <= MAX_AUDIO_SECONDS + 1:
                    raise RuntimeError("Video thiếu âm thanh hoặc không đúng thời lượng.")
                with self.lock:
                    if cancelled.is_set() or self.job != job or self.stopped:
                        return
                    out.replace(self.root / (job + ".mp4"))
                    self.state = "ready"
                    self.message = "Video tạo từ ảnh và giọng tổng hợp. Bấm phát để xem."
                    self.seconds = round(time.monotonic() - self.started, 1)
        except Exception:
            with self.lock:
                if self.job == job and not cancelled.is_set() and not self.stopped:
                    self.state = "error"
                    self.message = "Dựng video thất bại hoặc quá thời gian. Dùng văn bản/giọng cục bộ; kiểm tra mô hình."
                    self.seconds = round(time.monotonic() - self.started, 1)

    def stop(self, emergency=False):
        with self.lock:
            self.cancelled.set()
            self._terminate(self.proc)
            if emergency:
                self.stopped = True
            self.state = "cancelled"
            self.message = "Đã dừng hiển thị video; không tự phát lại."
            self.seconds = 0.0
            self.job = None
            return self.status()

    def resume(self):
        with self.lock:
            self.stopped = False
            self.state = "idle"
            self.message = ""
            return self.status()

    def video_path(self, job):
        with self.lock:
            if self.state != "ready" or self.stopped or job != self.job or not JOB_ID.fullmatch(job):
                return None
            file = self.root / (job + ".mp4")
            return file if file.is_file() and not file.is_symlink() else None

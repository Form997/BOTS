"""Acceptance tests for the display-only anatomy-inspired DCL driver."""
import json
import math
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import urlopen

from INTERFACE.avatar_bridge import create_bridge_server
from INTERFACE.embodiment_simulator import BodySimulator, SceneInput, demo_frames, load_dcl_limits, POLICY

ROOT = Path(__file__).resolve().parents[1]


class TestVirtualHumanBody(unittest.TestCase):
    def test_registered_governed_model_and_deterministic_frames(self):
        config = json.loads((ROOT / "dots.dcog.json").read_text())
        self.assertIn("NEURAL_SYSTEM/embodied_human_foundation.dcog", config["modules"])
        limits, digest = load_dcl_limits()
        self.assertEqual(len(digest), 64)
        self.assertEqual(len(limits), 11)
        self.assertEqual(demo_frames(), demo_frames())

    def test_bounds_and_speed_on_scripted_extreme_moves(self):
        sim = BodySimulator()
        before = sim.step(SceneInput())
        for i in range(400):
            sign = 1 if i < 200 else -1
            current = sim.step(SceneInput(gaze_x=sign, gaze_y=sign, gesture="wave",
                                         speaking=True, speech_open=1.0, workload=1))
            l = sim.limits
            self.assertLessEqual(abs(current.head_yaw_deg), l["head_yaw_limit"])
            self.assertLessEqual(abs(current.head_pitch_deg), l["head_pitch_limit"])
            self.assertLessEqual(abs(current.head_yaw_deg - before.head_yaw_deg), l["head_speed_limit"] * 0.05 + 1e-8)
            self.assertLessEqual(abs(current.shoulder_deg - before.shoulder_deg), l["limb_speed_limit"] * 0.05 + 1e-8)
            self.assertTrue(0 <= current.elbow_deg <= l["elbow_limit"])
            self.assertTrue(0 <= current.blink <= l["blink_limit"])
            self.assertTrue(0 <= current.jaw_open <= l["jaw_limit"])
            self.assertLessEqual(abs(current.breathing_scale - 1), l["breathing_limit"] + 1e-8)
            self.assertTrue(0 <= current.energy <= l["resource_limit"])
            before = current

    def test_synthetic_negative_feedback_and_unknown_not_zero(self):
        sim = BodySimulator()
        start = sim.step(SceneInput())
        self.assertIsNone(start.perceived_light)
        self.assertIsNone(start.perceived_noise)
        self.assertIsNone(start.day_phase)
        stressed = start
        for _ in range(100):
            stressed = sim.step(SceneInput(workload=1.0, light=0.0, noise=1.0, local_hour=23.99))
        self.assertLess(stressed.energy, start.energy)
        rested = stressed
        for _ in range(100):
            rested = sim.step(SceneInput(workload=0.0, visible=False, local_hour=24.0))
        self.assertGreater(rested.energy, stressed.energy)
        self.assertEqual(rested.mode, "rest")
        self.assertEqual(rested.day_phase, "night")

    def test_stop_latches_and_reduced_motion_is_neutral(self):
        sim = BodySimulator()
        moving = sim.step(SceneInput(speaking=True, speech_open=0.8, gesture="wave"))
        self.assertGreater(moving.jaw_open, 0)
        stopped = sim.step(SceneInput(emergency_stop=True))
        for scene in [SceneInput(speaking=True, speech_open=1), SceneInput(visible=False), SceneInput()]:
            frame = sim.step(scene)
            self.assertEqual(frame.mode, "stopped")
            self.assertEqual((frame.head_yaw_deg, frame.head_pitch_deg, frame.shoulder_deg, frame.elbow_deg,
                              frame.blink, frame.jaw_open, frame.breathing_scale), (0,0,0,0,0,0,1))
            self.assertEqual(frame.energy, stopped.energy)
        sim.resume()
        self.assertEqual(sim.step(SceneInput()).mode, "idle")
        frame = sim.step(SceneInput(reduced_motion=True, speaking=True, speech_open=1.0))
        self.assertEqual((frame.mode, frame.jaw_open, frame.breathing_scale), ("rest",0,1))

    def test_industries_do_not_change_capability_or_biological_truth(self):
        frames = [BodySimulator().step(SceneInput(domain=d, register="technical", speaking=True, speech_open=0.6))
                  for d in ("general","medicine","ecology","culture","society","engineering")]
        for f in frames:
            self.assertEqual(f.authority, "display_only")
            self.assertEqual(f.calibration, "engineering_simulation_not_biology")
            self.assertEqual(f.policy_digest, frames[0].policy_digest)
            self.assertEqual((f.energy, f.jaw_open, f.head_yaw_deg), (frames[0].energy, frames[0].jaw_open, frames[0].head_yaw_deg))

    def test_invalid_or_device_input_fails_without_mutation(self):
        sim = BodySimulator()
        for scene in [SceneInput(origin="device"), SceneInput(light=math.nan), SceneInput(noise=float("inf")),
                      SceneInput(gaze_x=1.01), SceneInput(speaking="yes"), SceneInput(domain="administrator"),
                      SceneInput(local_hour=-1), SceneInput(workload=True)]:
            with self.assertRaises(ValueError):
                sim.step(scene)
            self.assertEqual(sim.elapsed, 0)
        with self.assertRaises(ValueError):
            sim.step(SceneInput(), 1)
        self.assertEqual(sim.elapsed, 0)

    def test_changed_dcl_limit_drives_renderer_and_no_privilege_escalation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "body.dcog"
            text = POLICY.read_text(encoding="utf-8")
            path.write_text(text.replace("limit 35.0", "limit 10.0"), encoding="utf-8")
            sim = BodySimulator(path)
            self.assertEqual(sim.limits["head_yaw_limit"], 10)
            for _ in range(30):
                f = sim.step(SceneInput(gaze_x=1.0))
            self.assertLessEqual(f.head_yaw_deg, 10)
            path.write_text(text.replace('grant ["avatar.motion.clamp",', 'grant ["camera.raw", "avatar.motion.clamp",'), encoding="utf-8")
            with self.assertRaises(ValueError):
                BodySimulator(path)

    def test_readonly_bridge_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            server, runtime = create_bridge_server(port=0, db_path=Path(tmp) / "live.sqlite")
            worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
            try:
                origin = f"http://127.0.0.1:{server.server_address[1]}"
                with urlopen(origin + "/api/body/policy", timeout=5) as response:
                    policy = json.load(response)
                self.assertEqual(policy["authority"], "display_only")
                with urlopen(origin + "/api/body/demo", timeout=5) as response:
                    demo = json.load(response)
                self.assertEqual(len(demo["frames"]), 102)
                self.assertTrue(all(f["origin"] == "simulated" for f in demo["frames"]))
                self.assertEqual(demo["frames"][-1]["mode"], "stopped")
                self.assertEqual(policy["policy_digest"], demo["frames"][0]["policy_digest"])
            finally:
                server.shutdown(); server.server_close(); runtime.close(); worker.join(timeout=2)

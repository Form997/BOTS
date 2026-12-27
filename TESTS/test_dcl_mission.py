"""Acceptance tests: survival gates a task, but never implies task success."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from DCL.life import LifeError, compile_source, run_scenario
from DCL.life.mission import (MAGIC, compile_mission, inspect_mission,
                              local_approval, proposal, replay_mission,
                              resume_mission, run_mission)
from DCL.life.runtime import canonical, digest

ROOT = Path(__file__).resolve().parents[1]
LIFE = ROOT / "DCL/life/examples/sun.dclife"
MISSION = ROOT / "DCL/life/examples/recovery.dcltask"
SCENARIO = ROOT / "DCL/life/examples/recovery.json"


class MissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = MISSION.read_text(encoding="utf-8")
        cls.life = compile_source(LIFE.read_text(encoding="utf-8"))
        cls.mission = compile_mission(cls.source, cls.life)
        cls.approval = local_approval(cls.life, cls.mission, "test_operator")
        cls.inputs = json.loads(SCENARIO.read_text())

    def run_fixture(self, inputs=None, source=None):
        mission = self.mission if source is None else compile_mission(source, self.life)
        approval = local_approval(self.life, mission, "test_operator")
        return run_mission(self.life, mission, approval, self.inputs if inputs is None else inputs)

    @staticmethod
    def events(trace, name):
        return [e for f in trace["frames"] for e in f["task_events"] if e["event"] == name]

    def test_compile_and_proposal_deterministic(self):
        self.assertEqual(self.mission, compile_mission(self.source, self.life))
        p = proposal(self.life, self.mission)
        self.assertEqual(p["scope"], "local_observation")
        self.assertEqual(p["steps"], ["baseline", "recovery"])
        self.assertEqual(p["work_budget"], 2)

    def test_mandatory_lifecycle_contract(self):
        life = compile_source("life 0.1 NoRest\nstate x 0..10 = 0\nsense warmth 0..100\nrule tickup when true:\n set x = 1\nend\n")
        with self.assertRaises(LifeError):
            compile_mission(self.source, life)

    def test_simulation_exact_pause_and_resume(self):
        t = self.run_fixture()
        f = t["frames"]
        self.assertEqual([x["tick"] for x in self.events(t, "task_step_completed")], [1, 17])
        self.assertEqual([x["tick"] for x in self.events(t, "task_paused")], [5])
        self.assertEqual([x["tick"] for x in self.events(t, "task_resumed")], [17])
        self.assertEqual([x["tick"] for x in self.events(t, "task_completed")], [17])
        for tick in range(5, 17):
            self.assertEqual(f[tick-1]["life"]["snapshot"]["states"]["resting"], 1)
            self.assertEqual(f[tick-1]["task"]["phase"], "paused")
            self.assertEqual(f[tick-1]["task"]["completed_steps"], 1)
        self.assertNotIn("rest", f[14]["life"]["events"])
        self.assertNotIn("rest", f[15]["life"]["events"])
        self.assertEqual(t["final"]["task"]["phase"], "completed")
        self.assertEqual(t["final"]["life"]["tick"], 20)

    def test_requires_true_cannot_bypass_rest(self):
        t = self.run_fixture(source=self.source.replace(
            "requires reserve >= 3 and hydration >= 2 and known(warmth)", "requires true"))
        self.assertEqual([e["tick"] for e in self.events(t, "task_step_completed")], [1, 17])

    def test_task_does_not_change_lifecycle(self):
        task = self.run_fixture()
        standalone = run_scenario(self.life, [x["senses"] for x in self.inputs])
        self.assertEqual([x["life"] for x in task["frames"]], standalone["frames"])
        self.assertEqual(task["final"]["life"], standalone["final"])

    def test_receipts_observed_not_verified_and_match_snapshot(self):
        t = self.run_fixture()
        receipts = t["final"]["task"]["receipts"]
        self.assertEqual([(r["step"], r["value"]) for r in receipts], [("baseline", 90), ("recovery", 50)])
        for r in receipts:
            snap = t["frames"][r["tick"]-1]["life"]["snapshot"]
            self.assertEqual(r["life_snapshot_sha256"], digest(snap))
            self.assertEqual(r["value"], snap["senses"][r["field"]])
            self.assertEqual(r["epistemic_state"], "observed")
            self.assertEqual(r["source"], "synthetic_environment")

    def test_missing_observation_cannot_be_counted(self):
        t = self.run_fixture([{"senses":{"food_near":1,"water_near":1}}] * 20)
        self.assertEqual(t["final"]["task"]["phase"], "timed_out")
        self.assertEqual(t["final"]["task"]["receipts"], [])
        self.assertFalse(self.events(t, "task_completed"))

    def test_false_acceptance_does_not_complete(self):
        source = self.source.replace("recovery <= 70", "recovery < 5")
        t = self.run_fixture(source=source)
        self.assertEqual(t["final"]["task"]["completed_steps"], 2)
        self.assertEqual(t["final"]["task"]["phase"], "rejected")
        self.assertFalse(self.events(t, "task_completed"))

    def test_expression_error_does_not_complete(self):
        source = self.source.replace("baseline > 70", "baseline * 1000000000 > 70")
        t = self.run_fixture(source=source)
        self.assertEqual(t["final"]["task"]["phase"], "failed")
        self.assertEqual(t["final"]["task"]["reason"], "expression_error")
        self.assertFalse(self.events(t, "task_completed"))

    def test_tick_budget_expires_in_rest(self):
        t = self.run_fixture(source=self.source.replace("ticks 20", "ticks 12"))
        self.assertEqual(t["final"]["task"]["phase"], "timed_out")
        self.assertEqual([x["tick"] for x in self.events(t, "task_timed_out")], [12])
        self.assertEqual(t["final"]["life"]["tick"], 20)
        self.assertFalse(self.events(t, "task_completed"))

    def test_manager_stop_before_start(self):
        t = self.run_fixture([{"manager_stop":True}, *self.inputs])
        self.assertEqual(t["final"]["task"]["phase"], "stopped")
        self.assertEqual(t["final"]["task"]["completed_steps"], 0)
        self.assertEqual(t["final"]["life"]["tick"], 0)
        self.assertTrue(t["final"]["life"]["stopped"])
        self.assertFalse(self.events(t, "task_started"))
        self.assertEqual(t["unused_frames"], 20)

    def test_manager_stop_during_rest_and_refuse_resume(self):
        t = self.run_fixture(self.inputs[:9] + [{"manager_stop": True}] + self.inputs[9:])
        self.assertEqual(t["final"]["task"]["completed_steps"], 1)
        self.assertEqual(t["final"]["task"]["phase"], "stopped")
        self.assertFalse(self.events(t, "task_completed"))
        with self.assertRaises(LifeError):
            resume_mission(self.life, self.mission, self.approval, t, self.inputs)

    def test_lifecycle_halt_takes_precedence_same_tick(self):
        life = compile_source("""
life 0.1 Halt
state resting 0..1 = 0
sense warmth 0..100
rule stop_now when tick >= 1:
    halt
end
""")
        source = """mission 0.1 HaltTest
scope local_observation
budget ticks 4 work 1
requires true
step sample when true capture warmth
accept when sample >= 0
"""
        mission = compile_mission(source, life)
        t = run_mission(life, mission, local_approval(life, mission, "demo"), [{"senses":{"warmth":42}}])
        self.assertEqual(t["final"]["task"]["phase"], "stopped")
        self.assertFalse(t["final"]["task"]["receipts"])
        self.assertFalse(self.events(t, "task_completed"))

    def test_resume_from_checkpoint_no_duplicate_completion(self):
        original = self.run_fixture()
        prefix = self.run_fixture(self.inputs[:15])
        resumed = resume_mission(self.life, self.mission, self.approval, prefix, self.inputs[15:])
        self.assertEqual(resumed, original)
        after = resume_mission(self.life, self.mission, self.approval, resumed, self.inputs[:2])
        self.assertEqual(len(self.events(after, "task_completed")), 1)
        self.assertEqual(len(after["final"]["task"]["receipts"]), 2)
        self.assertEqual(after["final"]["life"]["tick"], 22)

    def test_forged_trace_rejected_even_with_rehashed_receipt(self):
        trace = self.run_fixture()
        bad = deepcopy(trace)
        bad["final"]["task"]["receipts"][0]["value"] = 123
        bad.pop("sha256")
        bad["sha256"] = digest(bad)
        with self.assertRaises(LifeError):
            replay_mission(self.life, self.mission, self.approval, bad)

    def test_approval_required_exact_binding(self):
        for approval in (None, {}, dict(self.approval, authority="admin"),
                         dict(self.approval, proposal=dict(self.approval["proposal"],scope="external"))):
            with self.subTest(approval=approval), self.assertRaises(LifeError):
                run_mission(self.life, self.mission, approval, self.inputs)
        different = compile_mission(self.source.replace("ticks 20", "ticks 21"), self.life)
        with self.assertRaises(LifeError):
            run_mission(self.life, different, self.approval, self.inputs)

    def test_bytecode_binding_and_forged_ir(self):
        other_life = compile_source(LIFE.read_text() + "\n# other program\n")
        with self.assertRaises(LifeError):
            inspect_mission(self.mission, other_life)
        obj = json.loads(self.mission.split(b"\n",2)[2])
        obj["program"]["requires"] = ["const", True]
        payload = canonical(obj)
        fake = MAGIC + hashlib.sha256(payload).hexdigest().encode() + b"\n" + payload
        with self.assertRaises(LifeError):
            inspect_mission(fake, self.life)

    def test_no_extra_authority_or_unverified_evidence(self):
        for text in (
            self.source.replace("scope local_observation", "scope external"),
            self.source.replace("capture warmth", "capture discomfort"),
            self.source.replace("capture warmth", "capture reserve"),
            self.source.replace("work 2", "work 1"),
            self.source.replace("ticks 20", "ticks 0"),
            self.source.replace("step recovery", "step baseline"),
            self.source.replace("accept when baseline > 70 and recovery <= 70", "accept when true"),
            self.source.replace("baseline > 70", "tick > 0 and baseline > 70"),
            self.source.replace("baseline > 70 and recovery <= 70", "baseline > 70 and reserve > 0"),
            self.source + "\ncommand send\n",
            self.source.replace("requires reserve >= 3 and hydration >= 2 and known(warmth)", "requires 1"),
        ):
            with self.subTest(text=text), self.assertRaises(LifeError):
                compile_mission(text, self.life)

    def test_malformed_or_hidden_frames_refused(self):
        for bad in ([{"manager_stop":"yes"}], [{"manager_stop":True,"senses":{"warmth":50}}],
                    [{"senses":{"warmth":True}}], [{"senses":{"warmth":101}}],
                    [{"senses":{"weather":12}}], [{"extra":1}],
                    [{"manager_stop":True}, {"senses":{"warmth":101}}]):
            with self.subTest(bad=bad), self.assertRaises(LifeError):
                self.run_fixture(bad)

    def test_cli_entrypoint_complete_and_resume(self):
        def cli(*args, code=0):
            r = subprocess.run([sys.executable, "-m", "DCL.life.mission", *map(str,args)],
                               cwd=ROOT, capture_output=True, text=True, timeout=20)
            self.assertEqual(r.returncode, code, r.stdout+r.stderr)
            return r.stdout
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d)
            life, mission, approval, trace, more, output = [directory / n for n in
                ("sun.dcll", "task.dclt", "approval.json", "trace.json", "more.json", "continued.json")]
            life.write_bytes(self.life)
            more.write_text('[{"senses":{"warmth":50}}]')
            cli("compile", life, MISSION, "-o", mission)
            cli("propose", life, mission)
            cli("approve-local", life, mission, "--operator", "test", "-o", approval)
            cli("run", life, mission, approval, SCENARIO, "-o", trace)
            cli("replay", life, mission, approval, trace)
            cli("resume", life, mission, approval, trace, more, "-o", output)
            cli("replay", life, mission, approval, output)
            self.assertEqual(json.loads(output.read_text())["final"]["life"]["tick"],21)
            approval.write_text("{}")
            cli("run", life, mission, approval, SCENARIO, "-o", trace, code=2)


if __name__ == "__main__":
    unittest.main()

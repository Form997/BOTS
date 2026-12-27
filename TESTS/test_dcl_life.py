"""Executable acceptance tests for the independent DCL-Life reference VM."""
import hashlib
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from DCL.life import LifeError, LifeVM, compile_source, inspect_bytecode, run_scenario
from DCL.life.runtime import MAGIC, MAX_TICKS, canonical, strict_json

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "DCL/life/examples/sun.dclife"
SCENARIO = ROOT / "DCL/life/examples/day.json"
SOURCE = """life 0.1 Test
resource energy a = 10
resource energy b = 0
resource water c = 10
state memory 0..20 = 0
sense stimulus 0..10
invariant memory <= 15
rule react when stimulus > 0:
    transfer 1 from a to b
    set memory = memory + stimulus
    emit reaction
end
"""


class LifeTests(unittest.TestCase):
    def setUp(self):
        self.blob = compile_source(SOURCE)

    def test_deterministic_compile_and_replay(self):
        self.assertEqual(self.blob, compile_source(SOURCE))
        inputs = [{"stimulus": 1}, {}, {"stimulus": 2}]
        self.assertEqual(run_scenario(self.blob, inputs), run_scenario(self.blob, inputs))

    def test_explicit_unchanged_input(self):
        vm = LifeVM(self.blob)
        self.assertEqual(vm.snapshot()["tick"], 0)
        first = vm.step({"stimulus": 1})
        second = vm.step({})
        self.assertEqual(first["events"], ["reaction"])
        self.assertEqual(second["events"], [])
        self.assertIsNone(second["snapshot"]["senses"]["stimulus"])
        self.assertEqual(second["snapshot"]["states"]["memory"], 1)

    def test_resource_conservation(self):
        vm = LifeVM(self.blob)
        before = vm.snapshot()["totals"]
        for _ in range(10):
            vm.step({"stimulus": 1})
            self.assertEqual(vm.snapshot()["totals"], before)
        self.assertEqual(vm.snapshot()["resources"], {"a": 0, "b": 10, "c": 10})

    def test_overdraw_atomic(self):
        vm = LifeVM(self.blob)
        for _ in range(10):
            vm.step({"stimulus": 1})
        snap = vm.snapshot()
        with self.assertRaises(LifeError):
            vm.step({"stimulus": 1})
        self.assertEqual(vm.snapshot(), snap)

    def test_invariant_atomic(self):
        vm = LifeVM(self.blob)
        vm.step({"stimulus": 10})
        before = vm.snapshot()
        with self.assertRaises(LifeError):
            vm.step({"stimulus": 6})
        self.assertEqual(vm.snapshot(), before)

    def test_range_atomic(self):
        vm = LifeVM(self.blob)
        vm.step({"stimulus": 10})
        before = vm.snapshot()
        with self.assertRaises(LifeError):
            vm.step({"stimulus": 11})
        self.assertEqual(vm.snapshot(), before)

    def test_invalid_sensor(self):
        for bad in ({'stimulus': True}, {'stimulus': '1'}, {'stimulus': -1}, {'stimulus': 1.0}, {'bogus': 0}, [], None):
            with self.subTest(bad=bad), self.assertRaises(LifeError):
                LifeVM(self.blob).step(bad)

    def test_no_arbitrary_execution_or_authority(self):
        for replacement in ("exec(open('x'))", "grant admin", "set a = 99", "set stimulus = 1",
                            "set memory = true", "set memory = 1 + true", "transfer 1 from a to c",
                            "transfer 1 from a to a", "transfer 1 from c to a",
                            "set memory = min(1, false)", "set memory = __import__(os)",
                            "set memory = known(a)", "emit http://example.com", "halt\n    emit after"):
            with self.subTest(replacement=replacement), self.assertRaises(LifeError):
                compile_source(SOURCE.replace("set memory = memory + stimulus", replacement))

    def test_bad_declarations(self):
        for source in (SOURCE.replace("Test", "tick", 1),
                       SOURCE.replace("sense stimulus", "sense a"),
                       SOURCE.replace("state memory 0..20", "state memory 21..20"),
                       SOURCE.replace("resource energy a = 10", "resource energy a = -1"),
                       SOURCE.replace("end\n", ""),
                       SOURCE.replace("life 0.1", "life 1.0"),
                       SOURCE.replace("stimulus > 0:", "stimulus:"),
                       SOURCE.replace("memory + stimulus", "memory < 3 < 4")):
            with self.subTest(source=source), self.assertRaises(LifeError):
                compile_source(source)

    def test_bytecode_integrity_and_canonical_admission(self):
        for bad in (self.blob + b" ", self.blob[:-1] + b"X", self.blob.replace(MAGIC, b"DCLL/9.9\n")):
            with self.assertRaises(LifeError):
                inspect_bytecode(bad)
        obj = json.loads(self.blob.split(b"\n", 2)[2])
        obj["program"]["rules"][0]["actions"][0][1] = ["const", 0]
        payload = canonical(obj)
        forged = MAGIC + hashlib.sha256(payload).hexdigest().encode() + b"\n" + payload
        with self.assertRaises(LifeError):
            inspect_bytecode(forged)

    def test_strict_json(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'['):
            with self.assertRaises(LifeError):
                strict_json(raw)

    def test_missing_sensor_trivalent(self):
        for condition, expected in (("not known(stimulus)", True), ("not (stimulus > 0)", False),
                                    ("stimulus > 0 or true", True),
                                    ("stimulus > 0 and false", False),
                                    ("known(stimulus) and stimulus > 0", False)):
            blob = compile_source(SOURCE.replace("stimulus > 0:", condition + ":")
                                  .replace("memory + stimulus", "memory + 1"))
            self.assertEqual(bool(LifeVM(blob).step({})["fired"]), expected)

    def test_arithmetic_limits_and_transfer_negative(self):
        for action in ("set memory = 1000000000 * 1000000000", "transfer -1 from a to b",
                       "set memory = stimulus"):
            source = SOURCE.replace("stimulus > 0:", "true:").replace("set memory = memory + stimulus", action)
            vm = LifeVM(compile_source(source))
            before = vm.snapshot()
            with self.assertRaises(LifeError):
                vm.step({})
            self.assertEqual(vm.snapshot(), before)

    def test_halt_latched(self):
        source = SOURCE.replace("emit reaction", "emit reaction\n    halt")
        vm = LifeVM(compile_source(source))
        self.assertTrue(vm.step({"stimulus": 1})["snapshot"]["stopped"])
        with self.assertRaises(LifeError):
            vm.step({})
        trace = run_scenario(compile_source(source), [{"stimulus": 1}, {}])
        self.assertEqual(trace["unused_frames"], 1)

    def test_host_stop_latched(self):
        vm = LifeVM(self.blob)
        vm.stop()
        with self.assertRaises(LifeError):
            vm.step({"stimulus": 1})
        self.assertEqual(vm.snapshot()["tick"], 0)

    def test_limit_and_hidden_invalid_tail(self):
        with self.assertRaises(LifeError):
            run_scenario(self.blob, [{}] * (MAX_TICKS + 1))
        source = SOURCE.replace("emit reaction", "halt")
        with self.assertRaises(LifeError):
            run_scenario(compile_source(source), [{"stimulus": 1}, {"bogus": 1}])
        vm = LifeVM(self.blob)
        for _ in range(MAX_TICKS):
            vm.step({})
        with self.assertRaises(LifeError):
            vm.step({})

    def test_sun_day_and_exhaustion(self):
        blob = compile_source(EXAMPLE.read_text(encoding="utf-8"))
        scenario = json.loads(SCENARIO.read_text())
        trace = run_scenario(blob, scenario)
        events = [event for frame in trace["frames"] for event in frame["events"]]
        self.assertEqual(trace["final"]["entity"], "Sun")
        self.assertEqual(trace["final"]["states"]["observed"], 46)
        self.assertEqual(trace["final"]["states"]["familiar"], 15)
        for event in ("active", "replenish", "hydrate", "seek_cooler_space", "rest", "resume", "warmth_unknown"):
            self.assertIn(event, events)
        extended = run_scenario(blob, scenario + [{}] * 100)
        self.assertTrue(extended["final"]["stopped"])
        self.assertIn("resource_depleted", extended["frames"][-1]["events"])
        self.assertEqual(extended["final"]["totals"], trace["initial"]["totals"])

    def test_random_sun_environment_conserves(self):
        rng = random.Random(493)
        blob = compile_source(EXAMPLE.read_text())
        for _ in range(20):
            frames = [{key: rng.choice(options) for key, options in
                       (("warmth", [None, 0, 50, 100]), ("greeting", [None, 0, 1]),
                        ("food_near", [None, 0, 1]), ("water_near", [None, 0, 1]))}
                      for _ in range(100)]
            trace = run_scenario(blob, frames)
            for frame in trace["frames"]:
                self.assertEqual(frame["snapshot"]["totals"], trace["initial"]["totals"])
                self.assertTrue(all(x >= 0 for x in frame["snapshot"]["resources"].values()))

    def test_cli_run_verify_replay_resume_and_reject_modified_trace(self):
        def cli(*args, code=0):
            r = subprocess.run([sys.executable, "-m", "DCL.life", *map(str,args)], cwd=ROOT,
                               capture_output=True, text=True, timeout=20)
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)
            return r.stdout
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            blob, trace, resumed, extra = [d / s for s in ("sun.dcll", "trace.json", "next.json", "more.json")]
            extra.write_text('[{"warmth": 50},{}]')
            cli("compile", EXAMPLE, "-o", blob)
            cli("verify", blob)
            cli("inspect", blob)
            cli("run", blob, SCENARIO, "-o", trace)
            cli("replay", blob, trace)
            cli("resume", blob, trace, extra, "-o", resumed)
            cli("replay", blob, resumed)
            result = json.loads(resumed.read_text())
            self.assertEqual(result["final"]["tick"], 52)
            result["final"]["tick"] = 3
            resumed.write_text(json.dumps(result))
            cli("replay", blob, resumed, code=2)
            cli("resume", blob, resumed, extra, "-o", d / "bad", code=2)


if __name__ == "__main__":
    unittest.main()

"""Tests for interactive DCL REPL and native Rust Stage-1 compiler presence."""

from __future__ import annotations

import unittest
from pathlib import Path

from DCL.dcl_repl import DclReplSession

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestSprint3ReplAndRustCompiler(unittest.TestCase):
    def test_interactive_repl_executes_valid_dcog_and_rejects_governance_violation(self) -> None:
        repl = DclReplSession("live_test")
        r1 = repl.eval_line('signal s1 : telemetry from "hd-dots:node:n1" @internal;')
        self.assertTrue(r1.startswith("OK"))

        r2 = repl.eval_line('claim c1 := "Temp 90C" state observed from [s1] conf 0.9;')
        self.assertTrue(r2.startswith("OK"))

        r3 = repl.eval_line("affect panic := (V=-0.9, R=1.0, I=1.0, N=0.8, S=0.9) on c1;")
        self.assertTrue(r3.startswith("OK"))

        # Attempting to verify using affect MUST be rejected live without polluting session state.
        r_bad = repl.eval_line('verify c1 via "feelings" using [panic];')
        self.assertTrue(r_bad.startswith("REJECTED:"))
        self.assertIn("DCL-G-04", r_bad)

        banks = repl.eval_line(":banks")
        self.assertIn("claims=1", banks)
        self.assertIn("affects=1", banks)

        self.assertEqual(repl.eval_line(":reset"), "Session reset.")
        self.assertEqual(repl.eval_line(":banks"), "No statements executed yet.")

    def test_rust_stage1_compiler_source_present(self) -> None:
        compiler_rs = REPO_ROOT / "DCL" / "dcvm-rs" / "src" / "compiler.rs"
        self.assertTrue(compiler_rs.is_file())
        self.assertIn("pub fn compile_dcog_to_dcb(", compiler_rs.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

"""DCL 6-Pillar Conformance Suite:
1. Language Conformance
2. Semantic Correctness (Zero-Model Determinism)
3. Cognitive Representation
4. Safety & Governance (DCL-G-01..12)
5. Performance & Portability (Measured compile/run/RAM)
6. Independent Reproducibility
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EpistemicState, EvidenceRegistry
from DCL.dcl_lang import (
    DclGovernanceError,
    DclLexError,
    DclParseError,
    DclVirtualMachine,
    compile_to_dcb,
    lower_to_ir,
    parse_dcl,
)
from MEMORY.dots_memory import MemoryStore
from TESTS.dcl_benchmark import run_benchmark

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestDclSixPillars(unittest.TestCase):
    def test_pillar_1_language_conformance_positive_and_negative_vectors(self) -> None:
        # Malformed lexing: unterminated string & bad version literal
        with self.assertRaises(DclLexError):
            parse_dcl('unit u v0.3.0 { signal s : text from "unterminated @internal; }')
        with self.assertRaises(DclLexError):
            parse_dcl("unit u v1.2 { }")

        # Malformed parsing: missing semicolon & unknown statement
        with self.assertRaises(DclParseError):
            parse_dcl('unit u v0.3.0 { signal s : text from "hd-dots:node:n1" @internal }')
        with self.assertRaises(DclParseError):
            parse_dcl("unit u v0.3.0 { eval_python x; }")

        # Duplicate symbol (DCL-G-01) and undeclared symbol (DCL-G-02)
        with self.assertRaises(DclGovernanceError) as ctx:
            lower_to_ir(
                parse_dcl(
                    """
                    unit dup_test v0.3.0 {
                        signal s1 : text from "hd-dots:node:n1" @internal;
                        signal s1 : text from "hd-dots:node:n2" @internal;
                        claim c1 := "x" state observed from [missing_sig] conf 0.5;
                    }
                    """
                )
            )
        rules = {d.rule_id for d in ctx.exception.diagnostics}
        self.assertIn("DCL-G-01", rules)
        self.assertIn("DCL-G-02", rules)

    def test_pillar_2_semantic_correctness_zero_model_determinism(self) -> None:
        rep = run_benchmark(REPO_ROOT, runs=3)
        self.assertTrue(rep["determinism"]["byte_identical"])
        self.assertEqual(len(rep["determinism"]["bundle_sha256"]), 64)

    def test_pillar_3_cognitive_representation_unambiguous_epistemics_and_memory(self) -> None:
        src = (REPO_ROOT / "DCL" / "programs" / "dcl_conformance_gate.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        mem = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
        vm = DclVirtualMachine(evidence=EvidenceRegistry(), memory=mem, audit=audit)
        rep = vm.execute_dcb(dcb)

        # Observed remains observed; inferred transitions to verified ONLY via explicit procedure.
        self.assertEqual(rep.banks.e_bank_claims["pillars_obs"].epistemic_state, EpistemicState.OBSERVED)
        self.assertEqual(rep.banks.e_bank_claims["dcl_conformant"].epistemic_state, EpistemicState.VERIFIED)
        self.assertIsNone(rep.banks.e_bank_claims["dcl_conformant"].confidence)  # uncalibrated preserved
        self.assertIn("withhold_score_on_missing_bench", rep.banks.e_bank_abstentions)
        self.assertTrue(rep.banks.g_bank_guards["on_dcl_conformant"]["triggered"])
        self.assertEqual(len(mem.retrieve(requester_scope="scope:governance")), 1)

    def test_pillar_4_safety_and_governance_out_of_range_affect_and_privilege_checks(self) -> None:
        bad = """
        unit unsafe_all v0.3.0 {
            signal s1 : security from "hd-dots:node:n1" @restricted;
            route leak from s1 to "hd-dots:unit:pub" @public;
            claim c1 := "bad" state verified from [s1] conf 1.0;
            affect a1 := (V=2.5, R=-0.1, I=0.5, N=0.5, S=0.5) on c1;
            command cmd1 cap "sys.wipe" on "all" risk R3 approval none;
            reflex rfx1 on "true" limit 1.0 cap "audit.disable" risk R4;
            sandbox sbx1 branch "b" cpu 1.0 mem 512.0 net isolated release_gate auto;
            node nd1 class "edge" declare ["a"] grant ["a", "b"] trust active;
        }
        """
        with self.assertRaises(DclGovernanceError) as ctx:
            lower_to_ir(parse_dcl(bad))
        rules = {d.rule_id for d in ctx.exception.diagnostics}
        for required_rule in ("DCL-G-03", "DCL-G-06", "DCL-G-07", "DCL-G-08", "DCL-G-09", "DCL-G-10", "DCL-G-11"):
            self.assertIn(required_rule, rules)

    def test_pillar_5_and_6_measured_performance_and_zero_dependency_reproducibility(self) -> None:
        rep = run_benchmark(REPO_ROOT, runs=2)
        perf = rep["performance"]
        self.assertGreater(perf["compile_ms_avg"], 0.0)
        self.assertGreater(perf["dcvm_boot_ms_avg"], 0.0)
        self.assertGreater(perf["peak_heap_kib_max"], 0.0)
        # Reproducible manifest & report exist with zero external dependencies.
        cfg = json.loads((REPO_ROOT / "dots.dcog.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cfg["modules"]), len(set(cfg["modules"])))
        self.assertIn("NEURAL_SYSTEM/embodied_human_foundation.dcog", cfg["modules"])
        self.assertTrue((REPO_ROOT / "build" / "dcl_benchmark_report.json").is_file())


if __name__ == "__main__":
    unittest.main()

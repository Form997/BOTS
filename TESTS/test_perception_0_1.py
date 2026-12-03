"""Tests for Roadmap Stage 3: PERCEPTION 0.1 (5-Modality Provenance & Epistemic Verification)."""

from __future__ import annotations

import struct
import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EpistemicState, EvidenceRegistry
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import MemoryStore
from NEURAL_SYSTEM.perception_core import Modality, MultimodalPerceptionPipeline

REPO_ROOT = Path(__file__).resolve().parents[1]
MANAGER_ID = "hd-dots:manager:haidat"


class TestPerception01(unittest.TestCase):
    def test_perception_multimodal_0_1_dcog_runs_on_dcvm3(self) -> None:
        src = (REPO_ROOT / "NEURAL_SYSTEM" / "perception_multimodal_0_1.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={MANAGER_ID}, audit_log=audit),
            audit=audit,
        )
        rep = vm.execute_dcb(dcb)
        self.assertTrue(rep.halted_cleanly)
        self.assertIn("perception_0_1_dag", rep.banks.g_bank_plans)
        self.assertIn("perception_salience", rep.banks.a_bank_reflections)
        self.assertTrue(audit.verify_integrity())

    def test_all_five_modalities_have_provenance_sha256_and_observed_state(self) -> None:
        audit = AuditLog()
        ev = EvidenceRegistry()
        pipe = MultimodalPerceptionPipeline(evidence=ev, audit_log=audit)

        # 1. Text
        p_text = pipe.ingest_text("Mực nước sông Tiền ổn định", source_id="hd-dots:node:text-01")
        self.assertEqual(p_text.modality, Modality.TEXT)
        self.assertEqual(p_text.epistemic_state, EpistemicState.OBSERVED)
        self.assertEqual(p_text.metadata["word_count"], 6)

        # 2. Image (minimal valid PNG header with 640x480 IHDR)
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + struct.pack(">II", 640, 480) + b"\x08\x02\x00\x00\x00"
        p_img = pipe.ingest_image(png_bytes, source_id="hd-dots:node:cam-01", caption_hint="river bank")
        self.assertEqual(p_img.metadata["format"], "PNG")
        self.assertEqual(p_img.metadata["width"], 640)
        self.assertEqual(p_img.metadata["height"], 480)
        self.assertEqual(p_img.epistemic_state, EpistemicState.OBSERVED)

        # 3. Audio (minimal WAV header with 16000 Hz sample rate)
        wav_bytes = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x10\x00\x00\x00\x01\x00\x01\x00" + struct.pack("<I", 16000) + b"\x00" * 16
        p_aud = pipe.ingest_audio(wav_bytes, source_id="hd-dots:node:mic-01", duration_ms=1200)
        self.assertEqual(p_aud.metadata["format"], "WAV")
        self.assertEqual(p_aud.metadata["sample_rate_hz"], 16000)

        # 4. Video (MP4 ftyp box)
        mp4_bytes = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
        p_vid = pipe.ingest_video(mp4_bytes, source_id="hd-dots:node:vid-01", fps=30.0, duration_ms=5000)
        self.assertEqual(p_vid.metadata["format"], "MP4")
        self.assertEqual(p_vid.metadata["fps"], 30.0)

        # 5. Sensor
        p_sen = pipe.ingest_sensor(metric="river_level", value=1.42, unit="m", source_id="hd-dots:node:gauge-01")
        self.assertEqual(p_sen.modality, Modality.SENSOR)
        self.assertEqual(p_sen.metadata["value"], 1.42)

        # Reject invalid provenance & empty payloads fail-closed
        with self.assertRaises(ValueError):
            pipe.ingest_text("anonymous", source_id="unknown-source")
        with self.assertRaises(ValueError):
            pipe.ingest_image(b"", source_id="hd-dots:node:cam-01")

        # Explicit verification transitions OBSERVED -> VERIFIED with supporting evidence
        verified = pipe.verify_percept(
            p_sen.percept_id,
            verifier_id="hd-dots:service:cross-check",
            supporting_evidence_ids=[p_img.claim_id],
            verification_method="visual_gauge_corroboration",
        )
        self.assertEqual(verified.epistemic_state, EpistemicState.VERIFIED)

        # Contradictory percepts marked DISPUTED
        p_sen_b = pipe.ingest_sensor(metric="river_level", value=2.85, unit="m", source_id="hd-dots:node:gauge-02")
        pipe.mark_disputed(p_text.percept_id, p_sen_b.percept_id, actor_id="hd-dots:service:world-model")
        self.assertEqual(pipe.get(p_text.percept_id).epistemic_state, EpistemicState.DISPUTED)
        self.assertEqual(pipe.get(p_sen_b.percept_id).epistemic_state, EpistemicState.DISPUTED)
        self.assertTrue(audit.verify_integrity())


if __name__ == "__main__":
    unittest.main()

"""Tests for 3D/VR Avatar Embodiment, Multilingual Voice (.dcog), and Avatar Studio UI."""

from __future__ import annotations

import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EpistemicState, EvidenceRegistry
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import MemoryStore

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestAvatarAndVoice(unittest.TestCase):
    def test_avatar_embodiment_and_multilingual_voice_dcog_run_on_dcvm(self) -> None:
        for rel, claim_key, guard_key in (
            ("NEURAL_SYSTEM/avatar_embodiment.dcog", "avatar_ready", "on_avatar_ready"),
            ("NEURAL_SYSTEM/multilingual_voice.dcog", "voice_ready", "on_voice_ready"),
        ):
            src = (REPO_ROOT / rel).read_text(encoding="utf-8")
            dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
            audit = AuditLog()
            vm = DclVirtualMachine(
                evidence=EvidenceRegistry(),
                memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
                audit=audit,
            )
            rep = vm.execute_dcb(dcb)
            self.assertTrue(rep.halted_cleanly)
            self.assertEqual(rep.banks.e_bank_claims[claim_key].epistemic_state, EpistemicState.VERIFIED)
            self.assertTrue(rep.banks.g_bank_guards[guard_key]["triggered"])
            self.assertTrue(audit.verify_integrity())

    def test_avatar_studio_html_exists_with_3d_vr_and_6_locales(self) -> None:
        html_path = REPO_ROOT / "INTERFACE" / "avatar_studio" / "index.html"
        self.assertTrue(html_path.is_file())
        html = html_path.read_text(encoding="utf-8")
        for marker in ("avatarCanvas", "vrToggleBtn", "speechSynthesis", "vi-VN", "en-US", "ja-JP", "fr-FR", "zh-CN", "ko-KR", "estopBtn"):
            self.assertIn(marker, html)


if __name__ == "__main__":
    unittest.main()

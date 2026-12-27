"""Tests for the monorepo DCL builder and reproducible manifest generation."""

from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

from DCL.dcl_build import build_workspace


class TestDclMonorepoBuild(unittest.TestCase):
    def test_monorepo_dcl_build_is_reproducible_and_vm_verified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            m1 = build_workspace(out_dir=Path(tmp1) / "dcb", verify_on_vm=True)
            m2 = build_workspace(out_dir=Path(tmp2) / "dcb", verify_on_vm=True)

            self.assertEqual(m1["module_count"], len(json.loads((Path(__file__).resolve().parents[1] / "dots.dcog.json").read_text(encoding="utf-8"))["modules"]))
            self.assertEqual(m1, m2)
            for art in m1["artifacts"]:
                self.assertTrue(art["vm_verified"], f"Failed VM verify: {art['source']}")
                self.assertGreater(art["dcb_bytes"], 46)


if __name__ == "__main__":
    unittest.main()

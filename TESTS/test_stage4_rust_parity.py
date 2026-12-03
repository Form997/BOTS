"""Stage 4 tests: Verify Stage-1 Rust dcvm-rs opcode parity and zero-dependency manifest."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from DCL.dcl_lang import DclOpcode

REPO_ROOT = Path(__file__).resolve().parents[1]
RUST_DIR = REPO_ROOT / "DCL" / "dcvm-rs"


class TestStage4RustDcvmParity(unittest.TestCase):
    def test_rust_crate_files_exist_and_zero_external_dependencies(self) -> None:
        cargo = (RUST_DIR / "Cargo.toml").read_text(encoding="utf-8")
        self.assertIn('name = "dcvm-rs"', cargo)
        # Ensure [dependencies] section has no external crates declared.
        deps_section = cargo.split("[dependencies]", 1)[1].strip()
        non_comment = [
            ln.strip() for ln in deps_section.splitlines() if ln.strip() and not ln.strip().startswith("#")
        ]
        self.assertEqual(non_comment, [], "dcvm-rs MUST remain zero external dependencies.")

        for rel in ("src/sha256.rs", "src/dcb.rs", "src/vm.rs", "src/lib.rs", "src/main.rs"):
            self.assertTrue((RUST_DIR / rel).is_file(), f"Missing Rust source: {rel}")

    def test_opcode_table_byte_parity_between_stage0_and_rust_stage1(self) -> None:
        rust_dcb = (RUST_DIR / "src" / "dcb.rs").read_text(encoding="utf-8")
        rust_opcodes = {
            int(m.group(1), 16)
            for m in re.finditer(r"=\s*0x([0-9A-Fa-f]{2}),", rust_dcb)
        }
        stage0_opcodes = {int(op) for op in DclOpcode}
        self.assertEqual(
            rust_opcodes,
            stage0_opcodes,
            "Rust dcvm-rs opcode table MUST match Stage-0 DclOpcode byte-for-byte.",
        )


if __name__ == "__main__":
    unittest.main()

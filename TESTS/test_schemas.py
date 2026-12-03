"""Contract tests for machine-readable Foundation JSON Schemas."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "CORE" / "schemas"


class TestFoundationSchemas(unittest.TestCase):
    EXPECTED_SCHEMAS = [
        "envelope.schema.json",
        "error.schema.json",
        "epistemic_claim.schema.json",
        "authorization.schema.json",
        "audit_event.schema.json",
    ]

    def test_all_expected_schemas_exist_and_parse(self) -> None:
        for filename in self.EXPECTED_SCHEMAS:
            path = SCHEMA_DIR / filename
            self.assertTrue(path.is_file(), f"Missing schema: {filename}")
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                data.get("$schema"),
                "https://json-schema.org/draft/2020-12/schema",
                f"Schema {filename} must declare Draft 2020-12.",
            )
            self.assertEqual(data.get("type"), "object")
            self.assertIn("required", data)
            self.assertIn("properties", data)
            for req in data["required"]:
                self.assertIn(req, data["properties"], f"{filename} missing property for required '{req}'")


if __name__ == "__main__":
    unittest.main()

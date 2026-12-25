#!/usr/bin/env python3
"""Schema checks for the session-ledger example and since_t0 format."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = yaml.safe_load(
    (ROOT / "skills/session-ledger/references/entry.schema.yaml").read_text(encoding="utf-8")
)
EXAMPLE = yaml.safe_load(
    (ROOT / "skills/session-ledger/assets/day.example.yaml").read_text(encoding="utf-8")
)


class SchemaTests(unittest.TestCase):
    def test_example_matches_schema(self) -> None:
        errors = list(Draft202012Validator(SCHEMA).iter_errors(EXAMPLE))
        self.assertEqual(errors, [])

    def test_since_t0_omits_zero_units(self) -> None:
        pattern = re.compile(SCHEMA["$defs"]["entry"]["properties"]["since_t0"]["pattern"])
        for value in (
            "T0",
            "T0 + 0s",
            "T0 + 5m",
            "T0 + 1m27s",
            "T0 + 1h",
            "T0 + 1h05m",
            "T0 + 1h05m12s",
            "unknown",
        ):
            self.assertTrue(pattern.fullmatch(value), value)
        for value in ("T0 + 1m0s", "T0 + 0h5m0s", "T0 + 1h00m", "T0 + 1h0m", "T0+0s"):
            self.assertFalse(pattern.fullmatch(value), value)


if __name__ == "__main__":
    unittest.main()

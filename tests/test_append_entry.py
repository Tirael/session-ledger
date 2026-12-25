#!/usr/bin/env python3
"""Protocol tests for skills/session-ledger/scripts/append_entry.py."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/session-ledger/scripts"))

from append_entry import append_entry, fix_latest  # noqa: E402


def base_entry(**overrides):
    entry = {
        "id": "2026-11-13T15-30-00Z-a1b2",
        "timestamp": "2026-11-13T18:30:00+03:00",
        "duration_sec": 1,
        "tokens": {"input": 1, "output": 1},
        "user_request": "log",
        "requested_model": "unknown",
        "chosen_variant": "primary",
        "used_model": "unknown",
        "cost": {"usd": None, "note": "unknown"},
        "outcome": "logged",
    }
    entry.update(overrides)
    return entry


def read_day(ledger: Path, day: str = "2026-11-13") -> dict:
    return yaml.safe_load((ledger / f"{day}.yaml").read_text(encoding="utf-8"))


class AppendEntryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Path(self.tmp.name) / "session-ledger"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_concurrent_creates_keep_both_turns(self) -> None:
        barrier = threading.Barrier(2)
        errors: list[BaseException] = []

        def writer(n: int) -> None:
            try:
                barrier.wait()
                append_entry(
                    self.ledger,
                    base_entry(
                        id=f"2026-11-13T15-30-0{n}Z-w{n}w{n}",
                        turn_id=f"turn-{n}",
                        user_request=f"turn {n}",
                    ),
                    day="2026-11-13",
                    host_session_id=f"sess-{n}",
                    host_t0="2026-11-13T18:23:00+03:00",
                    turn_start="2026-11-13T18:23:00+03:00",
                )
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=writer, args=(n,)) for n in (1, 2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        ids = sorted(entry["turn_id"] for entry in read_day(self.ledger)["entries"])
        self.assertEqual(ids, ["turn-1", "turn-2"])

    def test_duplicate_turn_id_is_skipped(self) -> None:
        first = append_entry(
            self.ledger,
            base_entry(turn_id="turn-1"),
            day="2026-11-13",
            host_session_id="sess-a",
            host_t0="2026-11-13T18:23:00+03:00",
            turn_start="2026-11-13T18:23:00+03:00",
        )
        second = append_entry(
            self.ledger,
            base_entry(id="2026-11-13T15-30-01Z-zzzz", turn_id="turn-1"),
            day="2026-11-13",
            host_session_id="sess-a",
        )
        self.assertEqual(first["status"], "appended")
        self.assertEqual(second["status"], "duplicate")
        self.assertEqual(len(read_day(self.ledger)["entries"]), 1)

    def test_generated_session_id_survives_restart(self) -> None:
        first = append_entry(
            self.ledger,
            base_entry(turn_id="turn-1"),
            day="2026-11-13",
            conversation="local",
            host_t0="2026-11-13T18:23:00+03:00",
            turn_start="2026-11-13T18:23:00+03:00",
        )
        # Process restart: no in-memory session id, same conversation key.
        second = append_entry(
            self.ledger,
            base_entry(
                id="2026-11-13T16-05-12Z-c3d4",
                turn_id="turn-2",
                timestamp="2026-11-13T19:05:12+03:00",
            ),
            day="2026-11-13",
            conversation="local",
            turn_start="2026-11-13T19:03:37+03:00",
        )
        self.assertEqual(first["session_id"], second["session_id"])
        entries = read_day(self.ledger)["entries"]
        self.assertEqual(entries[0]["session_id"], entries[1]["session_id"])
        self.assertEqual(entries[1]["since_t0"], "T0 + 40m37s")

    def test_t0_recovers_across_midnight_from_previous_day_file(self) -> None:
        append_entry(
            self.ledger,
            base_entry(turn_id="turn-1"),
            day="2026-11-13",
            host_session_id="sess-a",
            host_t0="2026-11-13T23:50:00+03:00",
            turn_start="2026-11-13T23:50:00+03:00",
        )
        result = append_entry(
            self.ledger,
            base_entry(
                id="2026-11-13T21-10-00Z-bbbb",
                turn_id="turn-2",
                timestamp="2026-11-14T00:10:00+03:00",
            ),
            day="2026-11-14",
            host_session_id="sess-a",
            turn_start="2026-11-14T00:08:00+03:00",
        )
        self.assertEqual(result["status"], "appended")
        entry = read_day(self.ledger, "2026-11-14")["entries"][0]
        self.assertEqual(entry["session_started_at"], "2026-11-13T23:50:00+03:00")
        self.assertEqual(entry["since_t0"], "T0 + 18m")

    def test_fix_latest_refuses_foreign_tail(self) -> None:
        append_entry(
            self.ledger,
            base_entry(turn_id="turn-a"),
            day="2026-11-13",
            host_session_id="sess-a",
            host_t0="2026-11-13T18:23:00+03:00",
            turn_start="2026-11-13T18:23:00+03:00",
        )
        append_entry(
            self.ledger,
            base_entry(id="2026-11-13T15-31-00Z-b2b2", turn_id="turn-b"),
            day="2026-11-13",
            host_session_id="sess-b",
            host_t0="2026-11-13T18:24:00+03:00",
            turn_start="2026-11-13T18:24:00+03:00",
        )
        result = fix_latest(
            self.ledger,
            day="2026-11-13",
            session_id="sess-a",
            turn_id="turn-a",
            updates={"outcome": "fixed"},
        )
        self.assertEqual(result["status"], "refused")
        entries = read_day(self.ledger)["entries"]
        self.assertEqual([e["turn_id"] for e in entries], ["turn-a", "turn-b"])
        self.assertEqual(entries[0]["outcome"], "logged")

    def test_cli_appends_from_json(self) -> None:
        from append_entry import main

        payload = base_entry(turn_id="turn-cli")
        stdin_path = Path(self.tmp.name) / "entry.json"
        stdin_path.write_text(json.dumps(payload), encoding="utf-8")
        rc = main(
            [
                "--ledger-dir",
                str(self.ledger),
                "--day",
                "2026-11-13",
                "--host-session-id",
                "sess-cli",
                "--host-t0",
                "2026-11-13T18:23:00+03:00",
                "--turn-start",
                "2026-11-13T18:23:00+03:00",
                "--entry-json",
                json.dumps(payload),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertEqual(read_day(self.ledger)["entries"][0]["turn_id"], "turn-cli")


if __name__ == "__main__":
    unittest.main()

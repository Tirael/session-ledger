#!/usr/bin/env python3
"""Reference writer for the session-ledger protocol in SKILL.md."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import yaml

SCHEMA_VERSION = 2
DAY_NAME = "%Y-%m-%d"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def conversation_key(host_session_id: str | None, explicit_key: str | None) -> str:
    if host_session_id:
        return host_session_id
    if explicit_key:
        return explicit_key
    return "local"


def format_since_t0(start: datetime, t0: datetime) -> str:
    seconds = int((start - t0).total_seconds())
    if seconds < 0:
        seconds = 0
    if seconds == 0:
        return "T0 + 0s"
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    parts: list[str] = []
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return "T0 + " + "".join(parts)


def parse_ts(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


@contextmanager
def exclusive_lock(ledger_dir: Path) -> Iterator[None]:
    ledger_dir.mkdir(parents=True, exist_ok=True)
    lock_path = ledger_dir / ".lock"
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def load_yaml(path: Path) -> Any:
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return None
    return yaml.safe_load(text)


def dump_yaml(path: Path, doc: Any) -> None:
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")


def empty_day(day: str) -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "date": day, "entries": []}


def load_day(path: Path, day: str) -> dict[str, Any]:
    doc = load_yaml(path)
    if not isinstance(doc, dict):
        return empty_day(day)
    doc.setdefault("schema_version", SCHEMA_VERSION)
    doc.setdefault("date", day)
    doc.setdefault("entries", [])
    return doc


def load_registry(path: Path) -> dict[str, Any]:
    doc = load_yaml(path)
    if not isinstance(doc, dict):
        return {"schema_version": SCHEMA_VERSION, "sessions": {}}
    doc.setdefault("schema_version", SCHEMA_VERSION)
    doc.setdefault("sessions", {})
    return doc


def day_files_newest_first(ledger_dir: Path, today: date) -> list[Path]:
    files = []
    for path in ledger_dir.glob("????-??-??.yaml"):
        try:
            day = datetime.strptime(path.stem, DAY_NAME).date()
        except ValueError:
            continue
        if day <= today:
            files.append((day, path))
    files.sort(key=lambda item: item[0], reverse=True)
    return [path for _, path in files]


def recover_t0(
    ledger_dir: Path,
    today: date,
    session_id: str,
    host_t0: str | None,
    registry_row: dict[str, Any] | None,
) -> str | None:
    if host_t0:
        return host_t0
    if registry_row and registry_row.get("session_started_at"):
        return registry_row["session_started_at"]
    for path in reversed(day_files_newest_first(ledger_dir, today)):
        doc = load_yaml(path)
        if not isinstance(doc, dict):
            continue
        for entry in doc.get("entries") or []:
            if entry.get("session_id") == session_id and entry.get("session_started_at"):
                return entry["session_started_at"]
    return None


def append_entry(
    ledger_dir: Path,
    entry: dict[str, Any],
    *,
    day: str | None = None,
    host_session_id: str | None = None,
    conversation: str | None = None,
    host_t0: str | None = None,
    turn_start: str | None = None,
    generate_session_id: str | None = None,
) -> dict[str, Any]:
    """Append one turn. Returns {status, session_id, turn_id, path}."""
    today = date.fromisoformat(day) if day else utc_now().date()
    day_s = today.isoformat()
    path = ledger_dir / f"{day_s}.yaml"
    registry_path = ledger_dir / ".sessions.yaml"
    key = conversation_key(host_session_id, conversation)

    with exclusive_lock(ledger_dir):
        if not path.exists():
            dump_yaml(path, empty_day(day_s))
        doc = load_day(path, day_s)
        registry = load_registry(registry_path)
        row = registry["sessions"].get(key) or {}

        session_id = (
            host_session_id
            or entry.get("session_id")
            or row.get("session_id")
            or generate_session_id
        )
        if not session_id:
            stamp = utc_now().strftime("%Y-%m-%d")
            session_id = f"sess-{stamp}-{os.urandom(2).hex()}"

        t0 = recover_t0(
            ledger_dir,
            today,
            session_id,
            host_t0 or entry.get("session_started_at"),
            row,
        )

        turn_id = entry.get("turn_id")
        if not turn_id:
            start = turn_start or entry.get("timestamp")
            if not start:
                raise ValueError("turn_id or turn start / timestamp is required")
            turn_id = f"{session_id}:{start}"

        registry["sessions"][key] = {
            "session_id": session_id,
            "session_started_at": t0,
        }
        dump_yaml(registry_path, registry)

        if any(existing.get("turn_id") == turn_id for existing in doc["entries"]):
            return {
                "status": "duplicate",
                "session_id": session_id,
                "turn_id": turn_id,
                "path": str(path),
            }

        written = dict(entry)
        written["session_id"] = session_id
        written["turn_id"] = turn_id
        if t0:
            written["session_started_at"] = t0
        elif "session_started_at" not in written:
            written["session_started_at"] = None

        if written.get("since_t0") in (None, "", "unknown") and t0 and turn_start:
            written["since_t0"] = format_since_t0(parse_ts(turn_start), parse_ts(t0))
        elif not written.get("since_t0"):
            written["since_t0"] = "unknown"

        doc["entries"].append(written)
        dump_yaml(path, doc)
        return {
            "status": "appended",
            "session_id": session_id,
            "turn_id": turn_id,
            "path": str(path),
        }


def fix_latest(
    ledger_dir: Path,
    *,
    day: str,
    session_id: str,
    turn_id: str,
    updates: dict[str, Any],
) -> dict[str, Any]:
    path = ledger_dir / f"{day}.yaml"
    with exclusive_lock(ledger_dir):
        doc = load_day(path, day)
        if not doc["entries"]:
            return {"status": "missing"}
        latest = doc["entries"][-1]
        if latest.get("session_id") != session_id or latest.get("turn_id") != turn_id:
            return {"status": "refused", "latest_turn_id": latest.get("turn_id")}
        latest.update(updates)
        dump_yaml(path, doc)
        return {"status": "fixed", "turn_id": turn_id}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger-dir", default="session-ledger")
    parser.add_argument("--day")
    parser.add_argument("--host-session-id")
    parser.add_argument("--conversation")
    parser.add_argument("--host-t0")
    parser.add_argument("--turn-start")
    parser.add_argument("--entry-json", help="JSON object with entry fields")
    args = parser.parse_args(argv)
    entry = json.loads(args.entry_json) if args.entry_json else json.load(sys.stdin)
    result = append_entry(
        Path(args.ledger_dir),
        entry,
        day=args.day,
        host_session_id=args.host_session_id,
        conversation=args.conversation,
        host_t0=args.host_t0,
        turn_start=args.turn_start,
    )
    json.dump(result, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

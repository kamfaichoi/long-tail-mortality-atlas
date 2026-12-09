#!/usr/bin/env python3
"""Validate and archive a dated snapshot under data/archive/YYYY-MM-DD.json
and maintain data/archive/index.json manifest. Stdlib only.

Usage:
  python3 scripts/archive_snapshot.py --dry-run
  python3 scripts/archive_snapshot.py --snapshot data/snapshot-live.json --archive-dir data/archive
  python3 scripts/archive_snapshot.py --force
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def parse_generated_at(raw: str) -> datetime:
    if not raw or not isinstance(raw, str):
        raise ValueError("meta.generated_at is missing or not a string")
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def validate_snapshot(snap: dict) -> tuple[str, int, str]:
    if not isinstance(snap, dict):
        raise ValueError("Snapshot root must be a JSON object")
    meta = snap.get("meta")
    tokens = snap.get("tokens")
    if not isinstance(meta, dict):
        raise ValueError("Snapshot missing 'meta' object")
    if not isinstance(tokens, list) or not tokens:
        raise ValueError("Snapshot 'tokens' must be a non-empty list")
    n_tokens = meta.get("n_tokens")
    if n_tokens != len(tokens):
        raise ValueError(f"meta.n_tokens ({n_tokens}) != len(tokens) ({len(tokens)})")
    if not all(isinstance(t, dict) and t.get("address") for t in tokens):
        raise ValueError("Every token record must be an object with a non-empty 'address'")
    dt = parse_generated_at(meta.get("generated_at"))
    snap_date = dt.strftime("%Y-%m-%d")
    return snap_date, len(tokens), meta["generated_at"]


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Archive a validated snapshot to data/archive/YYYY-MM-DD.json and update index.json."
    )
    ap.add_argument(
        "--snapshot",
        default=str(ROOT / "data" / "snapshot-live.json"),
        help="Path to input snapshot JSON (default: data/snapshot-live.json)",
    )
    ap.add_argument(
        "--archive-dir",
        default=str(ROOT / "data" / "archive"),
        help="Archive output directory (default: data/archive)",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing dated archive file if present",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate snapshot and print planned archive/manifest updates without writing",
    )
    args = ap.parse_args()

    snap_path = Path(args.snapshot)
    if not snap_path.exists():
        print(f"Error: snapshot not found: {snap_path}", file=sys.stderr)
        return 1

    raw_bytes = snap_path.read_bytes()
    try:
        snap = json.loads(raw_bytes.decode("utf-8"))
        snap_date, n_tokens, generated_at = validate_snapshot(snap)
    except Exception as exc:
        print(f"Error: invalid snapshot ({exc})", file=sys.stderr)
        return 1

    archive_dir = Path(args.archive_dir)
    dest_path = archive_dir / f"{snap_date}.json"
    manifest_path = archive_dir / "index.json"
    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    if dest_path.exists() and not args.force:
        print(
            f"Refusing to overwrite existing archive {dest_path} (pass --force to overwrite).",
            file=sys.stderr,
        )
        return 1

    entry = {
        "date": snap_date,
        "file": dest_path.name,
        "n": n_tokens,
        "sha256": sha256,
        "generated_at": generated_at,
    }

    if args.dry_run:
        print(f"[DRY-RUN] Validated {snap_path}: date={snap_date}, n={n_tokens}, sha256={sha256[:12]}...")
        print(f"[DRY-RUN] Would write {dest_path} and update {manifest_path}")
        return 0

    archive_dir.mkdir(parents=True, exist_ok=True)
    dest_path.write_bytes(raw_bytes)

    existing = []
    if manifest_path.exists():
        try:
            prev = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(prev, dict) and isinstance(prev.get("snapshots"), list):
                existing = [s for s in prev["snapshots"] if isinstance(s, dict) and s.get("date") != snap_date]
        except Exception:
            existing = []

    existing.append(entry)
    existing.sort(key=lambda s: s["date"])
    manifest = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "snapshots": existing,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Archived {dest_path} (n={n_tokens}, sha256={sha256[:12]}...) and updated {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

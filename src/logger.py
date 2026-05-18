from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path


def _ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log_new(video_id: str, src: Path, dst: Path) -> None:
    print(f"[{_ts()}] NEW     {video_id}  {src}  →  {dst}", flush=True)


def log_dry_run(video_id: str, src: Path, dst: Path) -> None:
    print(f"[{_ts()}] DRY_RUN {video_id}  {src}  →  {dst}", flush=True)


def log_skipped(video_id: str, dst: Path) -> None:
    print(f"[{_ts()}] SKIPPED {video_id}  {dst}  (already exists)", flush=True)


def log_error(video_id: str, reason: str) -> None:
    print(f"[{_ts()}] ERROR   {video_id}  ({reason})", flush=True, file=sys.stderr)


def log_info(msg: str) -> None:
    print(f"[{_ts()}] INFO    {msg}", flush=True)

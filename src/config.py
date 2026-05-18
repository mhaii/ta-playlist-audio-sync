from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class OutputType(str, Enum):
    FLAT_ID = "flat_id"
    FLAT_NAME = "flat_name"
    ID = "id"
    NAME = "name"


@dataclass
class TargetItem:
    kind: str  # "all" | "playlist" | "channel" | "video"
    target_id: str | None = None


@dataclass
class Config:
    ta_token: str
    ta_url: str
    targets: list[TargetItem]
    library_path: Path
    output_path: Path
    output_type: OutputType
    cron: str | None
    dry_run: bool = False


_TARGET_RE = re.compile(r"^(playlist|channel|video):(.+)$")


def load_config() -> Config:
    errors: list[str] = []

    ta_token = os.environ.get("TA_TOKEN", "").strip()
    if not ta_token:
        errors.append("TA_TOKEN is required")

    ta_url = os.environ.get("TA_URL", "").strip().rstrip("/")
    if not ta_url:
        errors.append("TA_URL is required")

    raw_target = os.environ.get("TARGET", "").strip()
    targets: list[TargetItem] = []
    if not raw_target:
        errors.append("TARGET is required")
    else:
        parts = [p.strip() for p in raw_target.split(",") if p.strip()]
        has_all = "all" in parts
        if has_all and len(parts) > 1:
            errors.append('TARGET: "all" cannot be combined with other values')
        elif has_all:
            targets = [TargetItem(kind="all")]
        else:
            for part in parts:
                m = _TARGET_RE.match(part)
                if not m:
                    errors.append(
                        f'TARGET: invalid value "{part}" — must be [playlist|channel|video]:<id>'
                    )
                else:
                    targets.append(TargetItem(kind=m.group(1), target_id=m.group(2)))

    raw_library = os.environ.get("TA_LIBRARY_PATH", "").strip()
    library_path: Path = Path(".")
    if not raw_library:
        errors.append("TA_LIBRARY_PATH is required")
    else:
        library_path = Path(raw_library)
        if not library_path.exists():
            errors.append(f"TA_LIBRARY_PATH does not exist: {library_path}")
        elif not library_path.is_dir():
            errors.append(f"TA_LIBRARY_PATH is not a directory: {library_path}")

    raw_output = os.environ.get("OUTPUT_PATH", "").strip()
    output_path: Path = Path(".")
    if not raw_output:
        errors.append("OUTPUT_PATH is required")
    else:
        output_path = Path(raw_output)
        try:
            output_path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            errors.append(f"OUTPUT_PATH could not be created: {e}")

    raw_output_type = os.environ.get("OUTPUT_TYPE", "flat_id").strip().lower()
    output_type = OutputType.FLAT_ID
    try:
        output_type = OutputType(raw_output_type)
    except ValueError:
        valid = ", ".join(t.value for t in OutputType)
        errors.append(f'OUTPUT_TYPE: invalid value "{raw_output_type}" — must be one of: {valid}')

    dry_run = bool(os.environ.get("DRY_RUN", "").strip())

    cron = os.environ.get("CRON", "").strip() or None
    if cron:
        try:
            from croniter import croniter
            if not croniter.is_valid(cron):
                errors.append(f'CRON: invalid cron expression "{cron}"')
        except ImportError:
            pass  # validated at runtime

    if errors:
        for e in errors:
            print(f"[CONFIG ERROR] {e}")
        raise SystemExit(1)

    return Config(
        ta_token=ta_token,
        ta_url=ta_url,
        targets=targets,
        library_path=library_path,
        output_path=output_path,
        output_type=output_type,
        cron=cron,
        dry_run=dry_run,
    )

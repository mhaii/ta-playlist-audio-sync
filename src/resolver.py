from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import Config, TargetItem
from .ta_api import TAClient

VIDEO_EXTENSIONS = frozenset({".mp4", ".mkv", ".webm", ".avi", ".mov"})


@dataclass
class VideoFile:
    video_id: str
    channel_id: str
    src_path: Path
    playlist_id: str | None = None


def resolve(config: Config, client: TAClient) -> list[VideoFile]:
    results: list[VideoFile] = []
    seen: set[str] = set()

    for target in config.targets:
        if target.kind == "all":
            _walk_library(config.library_path, results, seen)
        elif target.kind == "channel":
            _walk_channel_dir(
                config.library_path / (target.target_id or ""),
                target.target_id or "",
                results,
                seen,
            )
        elif target.kind == "video":
            vf = _find_video(config.library_path, target.target_id or "")
            if vf and vf.video_id not in seen:
                results.append(vf)
                seen.add(vf.video_id)
        elif target.kind == "playlist":
            _resolve_playlist(target, config.library_path, client, results, seen)

    return results


def _walk_library(library: Path, results: list[VideoFile], seen: set[str]) -> None:
    for entry in sorted(library.iterdir()):
        if entry.is_dir():
            _walk_channel_dir(entry, entry.name, results, seen)


def _walk_channel_dir(
    channel_dir: Path,
    channel_id: str,
    results: list[VideoFile],
    seen: set[str],
) -> None:
    if not channel_dir.is_dir():
        return
    for f in sorted(channel_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS and f.stem not in seen:
            results.append(VideoFile(video_id=f.stem, channel_id=channel_id, src_path=f))
            seen.add(f.stem)


def _find_video(library: Path, video_id: str) -> VideoFile | None:
    for channel_dir in sorted(library.iterdir()):
        if not channel_dir.is_dir():
            continue
        for f in channel_dir.iterdir():
            if f.is_file() and f.stem == video_id and f.suffix.lower() in VIDEO_EXTENSIONS:
                return VideoFile(video_id=video_id, channel_id=channel_dir.name, src_path=f)
    return None


def _resolve_playlist(
    target: TargetItem,
    library: Path,
    client: TAClient,
    results: list[VideoFile],
    seen: set[str],
) -> None:
    playlist_id = target.target_id or ""
    video_ids = client.get_playlist_videos(playlist_id)
    for vid in video_ids:
        if vid in seen:
            continue
        vf = _find_video(library, vid)
        if vf:
            vf.playlist_id = playlist_id
            results.append(vf)
            seen.add(vid)

#!/usr/bin/env python3
from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

from src import logger
from src.config import Config, OutputType, load_config
from src.extractor import audio_extension, extract_audio
from src.metadata import has_embedded_metadata, write_metadata_from_ta
from src.resolver import VideoFile, resolve
from src.ta_api import TAClient, VideoMeta

_UNSAFE_CHARS = re.compile(r'[\\/:*?"<>|]')


def _sanitize(name: str) -> str:
    return _UNSAFE_CHARS.sub("_", name).strip()[:200]


def _compute_output_path(
    vf: VideoFile,
    output_type: OutputType,
    output_base: Path,
    ext: str,
    meta: VideoMeta | None,
    playlist_name: str | None,
) -> Path | None:
    if output_type == OutputType.FLAT_ID:
        return output_base / f"{vf.video_id}{ext}"

    if output_type == OutputType.FLAT_NAME:
        if meta is None:
            return None
        return output_base / f"{_sanitize(meta.title)}{ext}"

    if output_type == OutputType.ID:
        parent = vf.playlist_id if vf.playlist_id else vf.channel_id
        return output_base / parent / f"{vf.video_id}{ext}"

    if output_type == OutputType.NAME:
        if meta is None:
            return None
        if vf.playlist_id and playlist_name:
            parent = _sanitize(playlist_name)
        else:
            parent = _sanitize(meta.channel_name or vf.channel_id)
        return output_base / parent / f"{_sanitize(meta.title)}{ext}"

    return None


def run_once(config: Config, client: TAClient) -> None:
    logger.log_info("Starting extraction run")

    playlist_names: dict[str, str] = {}
    needs_meta_for_path = config.output_type in (OutputType.FLAT_NAME, OutputType.NAME)

    if config.output_type == OutputType.NAME:
        for target in config.targets:
            if target.kind == "playlist" and target.target_id:
                try:
                    playlist_names[target.target_id] = client.get_playlist_name(target.target_id)
                except Exception as e:
                    logger.log_info(f"Could not fetch playlist name for {target.target_id}: {e}")

    videos = resolve(config, client)
    logger.log_info(f"Resolved {len(videos)} video(s)")

    for vf in videos:
        try:
            ext = audio_extension(vf.src_path)

            meta: VideoMeta | None = None
            if needs_meta_for_path:
                try:
                    meta = client.get_video(vf.video_id)
                except Exception as e:
                    logger.log_error(vf.video_id, f"failed to fetch metadata for path: {e}")
                    continue

            playlist_name = playlist_names.get(vf.playlist_id) if vf.playlist_id else None
            dst = _compute_output_path(
                vf, config.output_type, config.output_path, ext, meta, playlist_name
            )

            if dst is None:
                logger.log_error(vf.video_id, "could not determine output path")
                continue

            if dst.exists():
                logger.log_skipped(vf.video_id, dst)
                continue

            if config.dry_run:
                logger.log_dry_run(vf.video_id, vf.src_path, dst)
                continue

            extract_audio(vf.src_path, dst)

            if not has_embedded_metadata(dst):
                if meta is None:
                    try:
                        meta = client.get_video(vf.video_id)
                    except Exception:
                        pass
                if meta:
                    write_metadata_from_ta(dst, meta)

            logger.log_new(vf.video_id, vf.src_path, dst)

        except Exception as e:
            logger.log_error(vf.video_id, str(e))

    logger.log_info("Extraction run complete")


def main() -> None:
    config = load_config()
    client = TAClient(config.ta_url, config.ta_token)

    if config.cron:
        from croniter import croniter

        logger.log_info(f"Running as service with cron schedule: {config.cron}")
        run_once(config, client)
        cron = croniter(config.cron, datetime.now())
        while True:
            next_run: datetime = cron.get_next(datetime)
            delay = (next_run - datetime.now()).total_seconds()
            logger.log_info(f"Next run at {next_run.strftime('%Y-%m-%d %H:%M:%S')} (in {delay:.0f}s)")
            if delay > 0:
                time.sleep(delay)
            run_once(config, client)
    else:
        run_once(config, client)


if __name__ == "__main__":
    main()

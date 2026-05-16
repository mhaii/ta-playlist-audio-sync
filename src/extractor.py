from __future__ import annotations

import json
import subprocess
from pathlib import Path

_CODEC_TO_EXT: dict[str, str] = {
    "aac": ".m4a",
    "mp3": ".mp3",
    "opus": ".opus",
    "vorbis": ".ogg",
    "flac": ".flac",
    "ac3": ".ac3",
    "eac3": ".eac3",
    "dts": ".dts",
    "alac": ".m4a",
    "pcm_s16le": ".wav",
    "pcm_s24le": ".wav",
}


def audio_extension(src: Path) -> str:
    codec = _probe_audio_codec(src)
    return _CODEC_TO_EXT.get(codec, ".mka")


def extract_audio(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["ffmpeg", "-i", str(src), "-vn", "-c:a", "copy", "-y", str(dst)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        # Surface the last non-empty line from stderr as the error reason
        lines = [l for l in result.stderr.splitlines() if l.strip()]
        raise RuntimeError(lines[-1] if lines else "ffmpeg failed")


def _probe_audio_codec(src: Path) -> str:
    result = subprocess.run(
        [
            "ffprobe", "-v", "quiet",
            "-print_format", "json",
            "-show_streams", "-select_streams", "a:0",
            str(src),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return "unknown"
    try:
        streams = json.loads(result.stdout).get("streams", [])
        return streams[0].get("codec_name", "unknown") if streams else "unknown"
    except (json.JSONDecodeError, IndexError):
        return "unknown"

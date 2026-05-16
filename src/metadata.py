from __future__ import annotations

from pathlib import Path

from mutagen import File as MutagenFile

from .ta_api import VideoMeta

# Tags that indicate a title is present across common formats:
# ID3 (mp3), MP4 (m4a/aac), Vorbis comment (ogg/opus/flac), ASF (wma), APEv2
_TITLE_KEYS = frozenset({"title", "TIT2", "\xa9nam", "Title", "TITLE"})


def has_embedded_metadata(path: Path) -> bool:
    try:
        f = MutagenFile(path)
        if f is None or f.tags is None:
            return False
        tags = f.tags
        for key in _TITLE_KEYS:
            if key in tags:
                return True
        # Vorbis/FLAC tags are case-insensitive dicts
        if hasattr(tags, "keys"):
            for k in tags.keys():
                if k.lower() == "title":
                    return True
        return False
    except Exception:
        return False


def write_metadata_from_ta(path: Path, meta: VideoMeta) -> None:
    try:
        f = MutagenFile(path, easy=True)
        if f is None:
            return
        if f.tags is None:
            f.add_tags()

        f.tags["title"] = meta.title
        f.tags["artist"] = meta.channel_name
        if meta.published:
            f.tags["date"] = meta.published[:4]
        if meta.description:
            f.tags["comment"] = meta.description[:500]
        if meta.tags:
            f.tags["genre"] = ", ".join(meta.tags[:5])

        f.save()
    except Exception:
        pass  # metadata write is best-effort; audio file is still valid

from __future__ import annotations

from dataclasses import dataclass, field

import requests


@dataclass
class VideoMeta:
    video_id: str
    title: str
    channel_id: str
    channel_name: str
    published: str | None
    description: str | None
    tags: list[str] = field(default_factory=list)


class TAClient:
    def __init__(self, base_url: str, token: str) -> None:
        self._base = base_url
        self._session = requests.Session()
        self._session.headers["Authorization"] = f"Token {token}"

    def _get(self, path: str, **params: str | int) -> dict:
        resp = self._session.get(f"{self._base}{path}", params=params, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def get_video(self, video_id: str) -> VideoMeta:
        data = self._get(f"/api/video/{video_id}/")
        return _parse_video(data["data"])

    def get_playlist_videos(self, playlist_id: str) -> list[str]:
        """Return all video IDs belonging to a playlist, walking pagination."""
        video_ids: list[str] = []
        page = 0
        while True:
            data = self._get("/api/video/", playlist=playlist_id, page=page)
            entries = data.get("data") or []
            if not entries:
                break
            video_ids.extend(v["youtube_id"] for v in entries if v.get("downloaded"))
            paginate = data.get("paginate", {})
            next_pages = paginate.get("next_pages") or []
            if not next_pages:
                break
            page = next_pages[0]
        return video_ids

    def get_playlist_name(self, playlist_id: str) -> str:
        data = self._get(f"/api/playlist/{playlist_id}/")
        return data.get("data", {}).get("playlist_name", playlist_id)

    def get_channel_name(self, channel_id: str) -> str:
        data = self._get(f"/api/channel/{channel_id}/")
        return data.get("data", {}).get("channel_name", channel_id)


def _parse_video(v: dict) -> VideoMeta:
    channel = v.get("channel") or {}
    return VideoMeta(
        video_id=v["youtube_id"],
        title=v.get("title") or v["youtube_id"],
        channel_id=channel.get("channel_id", ""),
        channel_name=channel.get("channel_name", ""),
        published=v.get("published"),
        description=v.get("description"),
        tags=v.get("tags") or [],
    )

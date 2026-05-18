from __future__ import annotations

import pytest
import requests
from unittest.mock import MagicMock, patch

from src.ta_api import TAClient, VideoMeta, _parse_video


@pytest.fixture
def client():
    return TAClient("http://ta.local", "token123")


class TestGetPlaylistVideos:
    def test_returns_only_downloaded_videos(self, client):
        entries = [
            {"youtube_id": "vid1", "downloaded": True},
            {"youtube_id": "vid2", "downloaded": False},
            {"youtube_id": "vid3", "downloaded": True},
        ]
        with patch.object(client, "_get", return_value={"data": entries, "paginate": {}}):
            assert client.get_playlist_videos("PL1") == ["vid1", "vid3"]

    def test_excludes_entries_with_no_downloaded_key(self, client):
        entries = [
            {"youtube_id": "vid1"},               # no key → falsy
            {"youtube_id": "vid2", "downloaded": True},
        ]
        with patch.object(client, "_get", return_value={"data": entries, "paginate": {}}):
            assert client.get_playlist_videos("PL1") == ["vid2"]

    def test_pagination_walks_all_pages(self, client):
        page0 = {"data": [{"youtube_id": "vid1", "downloaded": True}], "paginate": {"next_pages": [1]}}
        page1 = {"data": [{"youtube_id": "vid2", "downloaded": True}], "paginate": {"next_pages": []}}
        responses = iter([page0, page1])
        with patch.object(client, "_get", side_effect=lambda *a, **k: next(responses)):
            assert client.get_playlist_videos("PL1") == ["vid1", "vid2"]

    def test_stops_when_data_is_empty(self, client):
        with patch.object(client, "_get", return_value={"data": [], "paginate": {}}):
            assert client.get_playlist_videos("PL1") == []

    def test_handles_null_data_field(self, client):
        with patch.object(client, "_get", return_value={"data": None, "paginate": {}}):
            assert client.get_playlist_videos("PL1") == []

    def test_stops_when_next_pages_absent(self, client):
        page0 = {"data": [{"youtube_id": "vid1", "downloaded": True}], "paginate": {}}
        with patch.object(client, "_get", return_value=page0):
            result = client.get_playlist_videos("PL1")
        assert result == ["vid1"]


class TestGetVideo:
    def _raw(self, **overrides):
        base = {
            "youtube_id": "abc123",
            "title": "My Video",
            "channel": {"channel_id": "UC1", "channel_name": "My Channel"},
            "published": "2024-03-01",
            "description": "A description",
            "tags": ["a", "b"],
        }
        base.update(overrides)
        return base

    def test_parses_all_fields(self, client):
        with patch.object(client, "_get", return_value={"data": self._raw()}):
            meta = client.get_video("abc123")
        assert meta.video_id == "abc123"
        assert meta.title == "My Video"
        assert meta.channel_id == "UC1"
        assert meta.channel_name == "My Channel"
        assert meta.published == "2024-03-01"
        assert meta.description == "A description"
        assert meta.tags == ["a", "b"]

    def test_missing_channel_block_defaults_to_empty(self, client):
        raw = self._raw(channel={})
        with patch.object(client, "_get", return_value={"data": raw}):
            meta = client.get_video("abc123")
        assert meta.channel_id == ""
        assert meta.channel_name == ""

    def test_missing_title_falls_back_to_video_id(self, client):
        raw = {"youtube_id": "abc", "channel": {}}
        with patch.object(client, "_get", return_value={"data": raw}):
            meta = client.get_video("abc")
        assert meta.title == "abc"

    def test_null_tags_defaults_to_empty_list(self, client):
        raw = self._raw(tags=None)
        with patch.object(client, "_get", return_value={"data": raw}):
            meta = client.get_video("abc123")
        assert meta.tags == []


class TestGetPlaylistName:
    def test_returns_playlist_name(self, client):
        with patch.object(client, "_get", return_value={"data": {"playlist_name": "My Playlist"}}):
            assert client.get_playlist_name("PL1") == "My Playlist"

    def test_falls_back_to_id_when_name_missing(self, client):
        with patch.object(client, "_get", return_value={"data": {}}):
            assert client.get_playlist_name("PL1") == "PL1"


class TestGetChannelName:
    def test_returns_channel_name(self, client):
        with patch.object(client, "_get", return_value={"data": {"channel_name": "My Channel"}}):
            assert client.get_channel_name("UC1") == "My Channel"

    def test_falls_back_to_id_when_name_missing(self, client):
        with patch.object(client, "_get", return_value={"data": {}}):
            assert client.get_channel_name("UC1") == "UC1"


class TestHttpErrors:
    def test_raises_on_http_error(self, client):
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = requests.HTTPError("404 Not Found")
        with patch.object(client._session, "get", return_value=mock_resp):
            with pytest.raises(requests.HTTPError):
                client.get_video("abc")

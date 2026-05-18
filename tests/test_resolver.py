from __future__ import annotations

import pytest
from src.config import TargetItem
from src.resolver import VideoFile, resolve


class TestResolveAll:
    def test_returns_all_videos(self, make_config, mock_client):
        cfg = make_config([TargetItem(kind="all")])
        ids = {vf.video_id for vf in resolve(cfg, mock_client)}
        assert ids == {"vid1", "vid2", "vid3"}

    def test_sets_correct_channel_id(self, make_config, mock_client):
        cfg = make_config([TargetItem(kind="all")])
        by_id = {vf.video_id: vf for vf in resolve(cfg, mock_client)}
        assert by_id["vid1"].channel_id == "ch1"
        assert by_id["vid2"].channel_id == "ch1"
        assert by_id["vid3"].channel_id == "ch2"

    def test_no_playlist_id_set(self, make_config, mock_client):
        cfg = make_config([TargetItem(kind="all")])
        assert all(vf.playlist_id is None for vf in resolve(cfg, mock_client))

    def test_ignores_non_video_extensions(self, make_config, mock_client, library):
        (library / "ch1" / "notes.txt").touch()
        (library / "ch1" / "thumb.jpg").touch()
        (library / "ch1" / "info.nfo").touch()
        cfg = make_config([TargetItem(kind="all")])
        ids = {vf.video_id for vf in resolve(cfg, mock_client)}
        assert "notes" not in ids
        assert "thumb" not in ids
        assert "info" not in ids

    def test_does_not_recurse_into_non_dirs(self, make_config, mock_client, library):
        (library / "stray_file.mp4").touch()
        cfg = make_config([TargetItem(kind="all")])
        # stray_file is at library root, not inside a channel dir — should be ignored
        ids = {vf.video_id for vf in resolve(cfg, mock_client)}
        assert "stray_file" not in ids


class TestResolveChannel:
    def test_returns_only_that_channels_videos(self, make_config, mock_client):
        cfg = make_config([TargetItem(kind="channel", target_id="ch1")])
        ids = {vf.video_id for vf in resolve(cfg, mock_client)}
        assert ids == {"vid1", "vid2"}

    def test_excludes_other_channels(self, make_config, mock_client):
        cfg = make_config([TargetItem(kind="channel", target_id="ch2")])
        ids = {vf.video_id for vf in resolve(cfg, mock_client)}
        assert "vid1" not in ids and "vid2" not in ids

    def test_nonexistent_channel_returns_empty(self, make_config, mock_client):
        cfg = make_config([TargetItem(kind="channel", target_id="ch_missing")])
        assert resolve(cfg, mock_client) == []


class TestResolveVideo:
    def test_finds_specific_video(self, make_config, mock_client):
        cfg = make_config([TargetItem(kind="video", target_id="vid3")])
        results = resolve(cfg, mock_client)
        assert len(results) == 1
        assert results[0].video_id == "vid3"
        assert results[0].channel_id == "ch2"

    def test_missing_video_returns_empty(self, make_config, mock_client):
        cfg = make_config([TargetItem(kind="video", target_id="nonexistent")])
        assert resolve(cfg, mock_client) == []

    def test_does_not_call_api(self, make_config, mock_client):
        cfg = make_config([TargetItem(kind="video", target_id="vid1")])
        resolve(cfg, mock_client)
        mock_client.get_playlist_videos.assert_not_called()


class TestResolvePlaylist:
    def test_resolves_downloaded_videos(self, make_config, mock_client):
        mock_client.get_playlist_videos.return_value = ["vid1", "vid3"]
        cfg = make_config([TargetItem(kind="playlist", target_id="PL1")])
        ids = {vf.video_id for vf in resolve(cfg, mock_client)}
        assert ids == {"vid1", "vid3"}

    def test_sets_playlist_id_on_resolved_videos(self, make_config, mock_client):
        mock_client.get_playlist_videos.return_value = ["vid1"]
        cfg = make_config([TargetItem(kind="playlist", target_id="PL1")])
        results = resolve(cfg, mock_client)
        assert results[0].playlist_id == "PL1"

    def test_skips_videos_not_present_on_disk(self, make_config, mock_client):
        mock_client.get_playlist_videos.return_value = ["vid1", "not_on_disk"]
        cfg = make_config([TargetItem(kind="playlist", target_id="PL1")])
        results = resolve(cfg, mock_client)
        assert len(results) == 1
        assert results[0].video_id == "vid1"

    def test_empty_playlist_returns_empty(self, make_config, mock_client):
        mock_client.get_playlist_videos.return_value = []
        cfg = make_config([TargetItem(kind="playlist", target_id="PL1")])
        assert resolve(cfg, mock_client) == []


class TestDeduplication:
    def test_deduplicates_same_video_across_targets(self, make_config, mock_client):
        mock_client.get_playlist_videos.return_value = ["vid1"]
        cfg = make_config([
            TargetItem(kind="channel", target_id="ch1"),
            TargetItem(kind="playlist", target_id="PL1"),
        ])
        results = resolve(cfg, mock_client)
        assert [vf.video_id for vf in results].count("vid1") == 1

    def test_deduplicates_same_video_target_twice(self, make_config, mock_client):
        cfg = make_config([
            TargetItem(kind="video", target_id="vid1"),
            TargetItem(kind="video", target_id="vid1"),
        ])
        results = resolve(cfg, mock_client)
        assert len([vf for vf in results if vf.video_id == "vid1"]) == 1

    def test_deduplicates_across_all_and_playlist(self, make_config, mock_client):
        mock_client.get_playlist_videos.return_value = ["vid1", "vid2", "vid3"]
        cfg = make_config([
            TargetItem(kind="all"),
            TargetItem(kind="playlist", target_id="PL1"),
        ])
        results = resolve(cfg, mock_client)
        ids = [vf.video_id for vf in results]
        assert len(ids) == len(set(ids))

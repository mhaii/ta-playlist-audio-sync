from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

import extract_audio as ea
from extract_audio import _sanitize, _compute_output_path, run_once
from src.config import OutputType, TargetItem
from src.resolver import VideoFile


@pytest.fixture
def vf(library):
    return VideoFile(
        video_id="vid1",
        channel_id="ch1",
        src_path=library / "ch1" / "vid1.mp4",
        playlist_id=None,
    )


@pytest.fixture
def vf_playlist(library):
    return VideoFile(
        video_id="vid1",
        channel_id="ch1",
        src_path=library / "ch1" / "vid1.mp4",
        playlist_id="PL1",
    )


def _mocks(**overrides):
    """Default set of mocks for run_once dependencies."""
    defaults = {
        "resolve": MagicMock(return_value=[]),
        "audio_extension": MagicMock(return_value=".m4a"),
        "extract_audio": MagicMock(),
        "has_embedded_metadata": MagicMock(return_value=True),
        "write_metadata_from_ta": MagicMock(),
    }
    defaults.update(overrides)
    return defaults


class TestSanitize:
    def test_replaces_unsafe_chars(self):
        assert _sanitize('a/b:c*d?e"f<g>h|i') == "a_b_c_d_e_f_g_h_i"

    def test_replaces_backslash(self):
        assert _sanitize("a\\b") == "a_b"

    def test_truncates_to_200_chars(self):
        assert len(_sanitize("x" * 300)) == 200

    def test_strips_surrounding_whitespace(self):
        assert _sanitize("  hello  ") == "hello"

    def test_leaves_safe_string_unchanged(self):
        assert _sanitize("My Awesome Video 2024") == "My Awesome Video 2024"


class TestComputeOutputPath:
    def test_flat_id(self, output_dir, vf):
        p = _compute_output_path(vf, OutputType.FLAT_ID, output_dir, ".m4a", None, None)
        assert p == output_dir / "vid1.m4a"

    def test_flat_id_works_without_meta(self, output_dir, vf):
        p = _compute_output_path(vf, OutputType.FLAT_ID, output_dir, ".m4a", None, None)
        assert p is not None

    def test_flat_name_with_meta(self, output_dir, vf, make_meta):
        p = _compute_output_path(vf, OutputType.FLAT_NAME, output_dir, ".m4a", make_meta(title="My Video"), None)
        assert p == output_dir / "My Video.m4a"

    def test_flat_name_without_meta_returns_none(self, output_dir, vf):
        assert _compute_output_path(vf, OutputType.FLAT_NAME, output_dir, ".m4a", None, None) is None

    def test_flat_name_sanitizes_title(self, output_dir, vf, make_meta):
        p = _compute_output_path(vf, OutputType.FLAT_NAME, output_dir, ".m4a", make_meta(title="A: B/C"), None)
        assert p == output_dir / "A_ B_C.m4a"

    def test_id_uses_channel_when_no_playlist(self, output_dir, vf):
        p = _compute_output_path(vf, OutputType.ID, output_dir, ".m4a", None, None)
        assert p == output_dir / "ch1" / "vid1.m4a"

    def test_id_uses_playlist_id_when_set(self, output_dir, vf_playlist):
        p = _compute_output_path(vf_playlist, OutputType.ID, output_dir, ".m4a", None, None)
        assert p == output_dir / "PL1" / "vid1.m4a"

    def test_name_uses_playlist_name_when_available(self, output_dir, vf_playlist, make_meta):
        p = _compute_output_path(vf_playlist, OutputType.NAME, output_dir, ".m4a", make_meta(title="T"), "Best Playlist")
        assert p == output_dir / "Best Playlist" / "T.m4a"

    def test_name_falls_back_to_channel_name_when_no_playlist_name(self, output_dir, vf_playlist, make_meta):
        p = _compute_output_path(vf_playlist, OutputType.NAME, output_dir, ".m4a", make_meta(title="T", channel_name="Great Chan"), None)
        assert p == output_dir / "Great Chan" / "T.m4a"

    def test_name_falls_back_to_channel_id_when_channel_name_empty(self, output_dir, vf, make_meta):
        p = _compute_output_path(vf, OutputType.NAME, output_dir, ".m4a", make_meta(title="T", channel_name=""), None)
        assert p == output_dir / "ch1" / "T.m4a"

    def test_name_without_meta_returns_none(self, output_dir, vf):
        assert _compute_output_path(vf, OutputType.NAME, output_dir, ".m4a", None, None) is None


class TestRunOnce:
    def test_new_video_is_extracted(self, make_config, mock_client, vf):
        cfg = make_config([TargetItem(kind="all")])
        m = _mocks(resolve=MagicMock(return_value=[vf]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        m["extract_audio"].assert_called_once()

    def test_existing_output_file_is_skipped(self, make_config, mock_client, vf, output_dir):
        cfg = make_config([TargetItem(kind="all")])
        (output_dir / "vid1.m4a").touch()
        m = _mocks(resolve=MagicMock(return_value=[vf]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        m["extract_audio"].assert_not_called()

    def test_ffmpeg_error_is_caught_and_loop_continues(self, make_config, mock_client, library, output_dir):
        vf1 = VideoFile("vid1", "ch1", library / "ch1" / "vid1.mp4")
        vf2 = VideoFile("vid2", "ch1", library / "ch1" / "vid2.mkv")
        cfg = make_config([TargetItem(kind="all")])
        extract_mock = MagicMock(side_effect=[RuntimeError("ffmpeg failed"), None])
        m = _mocks(resolve=MagicMock(return_value=[vf1, vf2]), **{"extract_audio": extract_mock})
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)  # must not raise
        assert extract_mock.call_count == 2

    def test_meta_fetched_for_flat_name_output(self, make_config, mock_client, vf, make_meta):
        cfg = make_config([TargetItem(kind="all")], output_type=OutputType.FLAT_NAME)
        mock_client.get_video.return_value = make_meta(title="My Video")
        m = _mocks(resolve=MagicMock(return_value=[vf]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        mock_client.get_video.assert_called_with("vid1")

    def test_meta_fetch_fail_skips_video_for_name_output(self, make_config, mock_client, vf):
        cfg = make_config([TargetItem(kind="all")], output_type=OutputType.FLAT_NAME)
        mock_client.get_video.side_effect = Exception("API down")
        m = _mocks(resolve=MagicMock(return_value=[vf]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        m["extract_audio"].assert_not_called()

    def test_metadata_written_when_not_embedded(self, make_config, mock_client, vf, make_meta):
        cfg = make_config([TargetItem(kind="all")])
        mock_client.get_video.return_value = make_meta()
        m = _mocks(
            resolve=MagicMock(return_value=[vf]),
            has_embedded_metadata=MagicMock(return_value=False),
        )
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        m["write_metadata_from_ta"].assert_called_once()

    def test_metadata_not_written_when_already_embedded(self, make_config, mock_client, vf):
        cfg = make_config([TargetItem(kind="all")])
        m = _mocks(
            resolve=MagicMock(return_value=[vf]),
            has_embedded_metadata=MagicMock(return_value=True),
        )
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        m["write_metadata_from_ta"].assert_not_called()

    def test_meta_reused_for_tags_when_already_fetched_for_path(self, make_config, mock_client, vf, make_meta):
        """Meta fetched for FLAT_NAME path should be reused for tag writing, not re-fetched."""
        cfg = make_config([TargetItem(kind="all")], output_type=OutputType.FLAT_NAME)
        mock_client.get_video.return_value = make_meta(title="My Video")
        m = _mocks(
            resolve=MagicMock(return_value=[vf]),
            has_embedded_metadata=MagicMock(return_value=False),
        )
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        assert mock_client.get_video.call_count == 1

    def test_playlist_names_prefetched_for_name_output(self, make_config, mock_client, vf_playlist, make_meta):
        cfg = make_config([TargetItem(kind="playlist", target_id="PL1")], output_type=OutputType.NAME)
        mock_client.get_playlist_name.return_value = "My Playlist"
        mock_client.get_video.return_value = make_meta()
        m = _mocks(resolve=MagicMock(return_value=[vf_playlist]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        mock_client.get_playlist_name.assert_called_once_with("PL1")

    def test_playlist_name_fetch_failure_is_tolerated(self, make_config, mock_client, vf_playlist, make_meta):
        cfg = make_config([TargetItem(kind="playlist", target_id="PL1")], output_type=OutputType.NAME)
        mock_client.get_playlist_name.side_effect = Exception("API down")
        mock_client.get_video.return_value = make_meta()
        m = _mocks(resolve=MagicMock(return_value=[vf_playlist]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)  # must not raise

    def test_flat_id_does_not_prefetch_playlist_names(self, make_config, mock_client, vf_playlist):
        cfg = make_config([TargetItem(kind="playlist", target_id="PL1")], output_type=OutputType.FLAT_ID)
        m = _mocks(resolve=MagicMock(return_value=[vf_playlist]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        mock_client.get_playlist_name.assert_not_called()

    def test_dry_run_skips_ffmpeg(self, make_config, mock_client, vf):
        cfg = make_config([TargetItem(kind="all")])
        cfg.dry_run = True
        m = _mocks(resolve=MagicMock(return_value=[vf]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        m["extract_audio"].assert_not_called()

    def test_dry_run_skips_metadata_write(self, make_config, mock_client, vf):
        cfg = make_config([TargetItem(kind="all")])
        cfg.dry_run = True
        m = _mocks(resolve=MagicMock(return_value=[vf]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        m["write_metadata_from_ta"].assert_not_called()

    def test_dry_run_does_not_create_output_file(self, make_config, mock_client, vf, output_dir):
        cfg = make_config([TargetItem(kind="all")])
        cfg.dry_run = True
        m = _mocks(resolve=MagicMock(return_value=[vf]))
        with patch.multiple("extract_audio", **m):
            run_once(cfg, mock_client)
        assert not (output_dir / "vid1.m4a").exists()

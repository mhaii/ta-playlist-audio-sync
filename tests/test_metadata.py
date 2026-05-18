from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch

from src.metadata import has_embedded_metadata, write_metadata_from_ta


def _mutagen_file(tag_keys=()):
    """Return a mock mutagen File with the given tag keys present."""
    tags = MagicMock()
    key_set = set(tag_keys)
    tags.__contains__ = lambda self, k: k in key_set
    tags.keys = MagicMock(return_value=list(key_set))
    f = MagicMock()
    f.tags = tags
    return f


class TestHasEmbeddedMetadata:
    def test_true_for_id3_TIT2(self, tmp_path):
        f = _mutagen_file({"TIT2"})
        with patch("src.metadata.MutagenFile", return_value=f):
            assert has_embedded_metadata(tmp_path / "audio.mp3") is True

    def test_true_for_mp4_title_key(self, tmp_path):
        f = _mutagen_file({"\xa9nam"})
        with patch("src.metadata.MutagenFile", return_value=f):
            assert has_embedded_metadata(tmp_path / "audio.m4a") is True

    def test_true_for_vorbis_lowercase_title(self, tmp_path):
        f = _mutagen_file({"title"})
        with patch("src.metadata.MutagenFile", return_value=f):
            assert has_embedded_metadata(tmp_path / "audio.ogg") is True

    def test_true_for_vorbis_uppercase_title_via_case_insensitive_check(self, tmp_path):
        tags = MagicMock()
        tags.__contains__ = lambda self, k: False  # not in _TITLE_KEYS
        tags.keys = MagicMock(return_value=["TITLE"])
        f = MagicMock()
        f.tags = tags
        with patch("src.metadata.MutagenFile", return_value=f):
            assert has_embedded_metadata(tmp_path / "audio.flac") is True

    def test_false_when_tags_is_none(self, tmp_path):
        f = MagicMock()
        f.tags = None
        with patch("src.metadata.MutagenFile", return_value=f):
            assert has_embedded_metadata(tmp_path / "audio.mp3") is False

    def test_false_when_mutagen_returns_none(self, tmp_path):
        with patch("src.metadata.MutagenFile", return_value=None):
            assert has_embedded_metadata(tmp_path / "audio.mp3") is False

    def test_false_when_title_key_absent(self, tmp_path):
        f = _mutagen_file({"artist", "album"})
        with patch("src.metadata.MutagenFile", return_value=f):
            assert has_embedded_metadata(tmp_path / "audio.mp3") is False

    def test_false_on_exception(self, tmp_path):
        with patch("src.metadata.MutagenFile", side_effect=Exception("corrupt")):
            assert has_embedded_metadata(tmp_path / "audio.mp3") is False


class TestWriteMetadataFromTa:
    def _file_with_dict_tags(self):
        tags = {}
        f = MagicMock()
        f.tags = tags
        f.save = MagicMock()
        return f

    def test_writes_title_and_artist(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        meta = make_meta(title="My Video", channel_name="Great Channel")
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", meta)
        assert f.tags["title"] == "My Video"
        assert f.tags["artist"] == "Great Channel"

    def test_writes_year_from_published(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta(published="2023-06-15"))
        assert f.tags["date"] == "2023"

    def test_skips_date_when_published_is_none(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta(published=None))
        assert "date" not in f.tags

    def test_writes_description_as_comment(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta(description="hello"))
        assert f.tags["comment"] == "hello"

    def test_description_truncated_to_500_chars(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta(description="x" * 1000))
        assert len(f.tags["comment"]) == 500

    def test_skips_comment_when_no_description(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta(description=None))
        assert "comment" not in f.tags

    def test_writes_tags_as_genre(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta(tags=["rock", "pop"]))
        assert f.tags["genre"] == "rock, pop"

    def test_genre_limited_to_first_5_tags(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta(tags=list("abcdefg")))
        assert f.tags["genre"].count(",") == 4  # 5 items = 4 commas

    def test_skips_genre_when_tags_empty(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta(tags=[]))
        assert "genre" not in f.tags

    def test_calls_add_tags_when_tags_is_none(self, tmp_path, make_meta):
        real_tags = {}
        f = MagicMock()
        f.tags = None
        f.add_tags = MagicMock(side_effect=lambda: setattr(f, "tags", real_tags))
        f.save = MagicMock()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta())
        f.add_tags.assert_called_once()

    def test_exception_is_silently_swallowed(self, tmp_path, make_meta):
        with patch("src.metadata.MutagenFile", side_effect=Exception("boom")):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta())  # must not raise

    def test_none_file_returns_silently(self, tmp_path, make_meta):
        with patch("src.metadata.MutagenFile", return_value=None):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta())  # must not raise

    def test_file_is_saved(self, tmp_path, make_meta):
        f = self._file_with_dict_tags()
        with patch("src.metadata.MutagenFile", return_value=f):
            write_metadata_from_ta(tmp_path / "audio.mp3", make_meta())
        f.save.assert_called_once()

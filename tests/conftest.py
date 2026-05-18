from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import MagicMock

from src.config import Config, OutputType, TargetItem
from src.ta_api import TAClient, VideoMeta


@pytest.fixture
def library(tmp_path):
    """
    tmp_path/library/
      ch1/
        vid1.mp4
        vid2.mkv
      ch2/
        vid3.mp4
    """
    lib = tmp_path / "library"
    lib.mkdir()
    ch1 = lib / "ch1"
    ch1.mkdir()
    (ch1 / "vid1.mp4").touch()
    (ch1 / "vid2.mkv").touch()
    ch2 = lib / "ch2"
    ch2.mkdir()
    (ch2 / "vid3.mp4").touch()
    return lib


@pytest.fixture
def output_dir(tmp_path):
    out = tmp_path / "output"
    out.mkdir()
    return out


@pytest.fixture
def mock_client():
    return MagicMock(spec=TAClient)


@pytest.fixture
def make_config(library, output_dir):
    def _make(targets, output_type=OutputType.FLAT_ID):
        return Config(
            ta_token="token",
            ta_url="http://ta.local",
            targets=targets,
            library_path=library,
            output_path=output_dir,
            output_type=output_type,
            cron=None,
        )
    return _make


@pytest.fixture
def make_meta():
    def _make(**kwargs) -> VideoMeta:
        defaults = dict(
            video_id="vid1",
            title="Test Video",
            channel_id="ch1",
            channel_name="Channel One",
            published="2024-01-15",
            description="A test description",
            tags=["tag1", "tag2"],
        )
        defaults.update(kwargs)
        return VideoMeta(**defaults)
    return _make

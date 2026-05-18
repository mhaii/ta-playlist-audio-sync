from __future__ import annotations

import os
import pytest
from unittest.mock import patch

from src.config import Config, OutputType, TargetItem, load_config


def _env(tmp_path, **overrides):
    """Return a minimal valid env dict; override any key as needed."""
    lib = tmp_path / "lib"
    lib.mkdir(exist_ok=True)
    out = tmp_path / "out"
    base = {
        "TA_TOKEN": "mytoken",
        "TA_URL": "http://ta.local",
        "TARGET": "all",
        "TA_LIBRARY_PATH": str(lib),
        "OUTPUT_PATH": str(out),
        "OUTPUT_TYPE": "flat_id",
        "CRON": "",
    }
    base.update(overrides)
    return base


def load(env):
    with patch.dict(os.environ, env, clear=True):
        return load_config()


class TestValidConfig:
    def test_minimal_all_target(self, tmp_path):
        cfg = load(_env(tmp_path))
        assert cfg.ta_token == "mytoken"
        assert cfg.ta_url == "http://ta.local"
        assert cfg.targets == [TargetItem(kind="all")]
        assert cfg.output_type == OutputType.FLAT_ID
        assert cfg.cron is None

    def test_trailing_slash_stripped_from_url(self, tmp_path):
        cfg = load(_env(tmp_path, TA_URL="http://ta.local/"))
        assert cfg.ta_url == "http://ta.local"

    def test_playlist_target(self, tmp_path):
        cfg = load(_env(tmp_path, TARGET="playlist:PLabc123"))
        assert cfg.targets == [TargetItem(kind="playlist", target_id="PLabc123")]

    def test_channel_target(self, tmp_path):
        cfg = load(_env(tmp_path, TARGET="channel:UCabc123"))
        assert cfg.targets == [TargetItem(kind="channel", target_id="UCabc123")]

    def test_video_target(self, tmp_path):
        cfg = load(_env(tmp_path, TARGET="video:dQw4w9WgXcQ"))
        assert cfg.targets == [TargetItem(kind="video", target_id="dQw4w9WgXcQ")]

    def test_multiple_comma_separated_targets(self, tmp_path):
        cfg = load(_env(tmp_path, TARGET="playlist:PL1, channel:UC1, video:abc"))
        assert len(cfg.targets) == 3
        assert cfg.targets[0] == TargetItem(kind="playlist", target_id="PL1")
        assert cfg.targets[1] == TargetItem(kind="channel", target_id="UC1")
        assert cfg.targets[2] == TargetItem(kind="video", target_id="abc")

    @pytest.mark.parametrize("ot", ["flat_id", "flat_name", "id", "name"])
    def test_all_output_types(self, tmp_path, ot):
        cfg = load(_env(tmp_path, OUTPUT_TYPE=ot))
        assert cfg.output_type == OutputType(ot)

    def test_valid_cron(self, tmp_path):
        cfg = load(_env(tmp_path, CRON="0 2 * * *"))
        assert cfg.cron == "0 2 * * *"

    def test_output_path_created_if_missing(self, tmp_path):
        out = tmp_path / "new" / "nested" / "dir"
        load(_env(tmp_path, OUTPUT_PATH=str(out)))
        assert out.is_dir()

    def test_whitespace_trimmed_from_token(self, tmp_path):
        cfg = load(_env(tmp_path, TA_TOKEN="  tok  "))
        assert cfg.ta_token == "tok"

    def test_dry_run_false_by_default(self, tmp_path):
        cfg = load(_env(tmp_path))
        assert cfg.dry_run is False

    def test_dry_run_true_when_set(self, tmp_path):
        cfg = load(_env(tmp_path, DRY_RUN="1"))
        assert cfg.dry_run is True

    def test_dry_run_true_for_any_nonempty_value(self, tmp_path):
        for val in ("true", "yes", "1", "anything"):
            cfg = load(_env(tmp_path, DRY_RUN=val))
            assert cfg.dry_run is True


class TestConfigErrors:
    def test_missing_ta_token(self, tmp_path):
        with pytest.raises(SystemExit):
            load(_env(tmp_path, TA_TOKEN=""))

    def test_missing_ta_url(self, tmp_path):
        with pytest.raises(SystemExit):
            load(_env(tmp_path, TA_URL=""))

    def test_missing_target(self, tmp_path):
        with pytest.raises(SystemExit):
            load(_env(tmp_path, TARGET=""))

    def test_all_combined_with_other_target(self, tmp_path):
        with pytest.raises(SystemExit):
            load(_env(tmp_path, TARGET="all,playlist:PL1"))

    def test_invalid_target_format(self, tmp_path):
        with pytest.raises(SystemExit):
            load(_env(tmp_path, TARGET="badformat"))

    def test_invalid_output_type(self, tmp_path):
        with pytest.raises(SystemExit):
            load(_env(tmp_path, OUTPUT_TYPE="invalid_type"))

    def test_nonexistent_library_path(self, tmp_path):
        with pytest.raises(SystemExit):
            load(_env(tmp_path, TA_LIBRARY_PATH="/nonexistent/path/xyz"))

    def test_library_path_is_file_not_dir(self, tmp_path):
        f = tmp_path / "notadir.txt"
        f.touch()
        with pytest.raises(SystemExit):
            load(_env(tmp_path, TA_LIBRARY_PATH=str(f)))

    def test_invalid_cron_expression(self, tmp_path):
        with pytest.raises(SystemExit):
            load(_env(tmp_path, CRON="not-a-cron-expression"))

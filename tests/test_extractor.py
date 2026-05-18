from __future__ import annotations

import json
import pytest
from unittest.mock import MagicMock, patch

from src.extractor import audio_extension, extract_audio


def _proc(returncode=0, stdout="", stderr=""):
    r = MagicMock()
    r.returncode = returncode
    r.stdout = stdout
    r.stderr = stderr
    return r


def _probe_result(codec):
    return _proc(stdout=json.dumps({"streams": [{"codec_name": codec}]}))


class TestAudioExtension:
    @pytest.mark.parametrize("codec,expected", [
        ("aac",      ".m4a"),
        ("mp3",      ".mp3"),
        ("opus",     ".opus"),
        ("vorbis",   ".ogg"),
        ("flac",     ".flac"),
        ("ac3",      ".ac3"),
        ("eac3",     ".eac3"),
        ("dts",      ".dts"),
        ("alac",     ".m4a"),
        ("pcm_s16le", ".wav"),
        ("pcm_s24le", ".wav"),
    ])
    def test_known_codec_maps_to_correct_extension(self, codec, expected, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        with patch("subprocess.run", return_value=_probe_result(codec)):
            assert audio_extension(src) == expected

    def test_unknown_codec_returns_mka(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        with patch("subprocess.run", return_value=_probe_result("someweirdcodec")):
            assert audio_extension(src) == ".mka"

    def test_ffprobe_nonzero_exit_returns_mka(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        with patch("subprocess.run", return_value=_proc(returncode=1)):
            assert audio_extension(src) == ".mka"

    def test_empty_streams_returns_mka(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        with patch("subprocess.run", return_value=_proc(stdout=json.dumps({"streams": []}))):
            assert audio_extension(src) == ".mka"

    def test_invalid_json_output_returns_mka(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        with patch("subprocess.run", return_value=_proc(stdout="not json")):
            assert audio_extension(src) == ".mka"

    def test_missing_streams_key_returns_mka(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        with patch("subprocess.run", return_value=_proc(stdout=json.dumps({}))):
            assert audio_extension(src) == ".mka"


class TestExtractAudio:
    def test_success_does_not_raise(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        dst = tmp_path / "out" / "audio.m4a"
        with patch("subprocess.run", return_value=_proc(returncode=0)):
            extract_audio(src, dst)  # no exception

    def test_creates_parent_directories(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        dst = tmp_path / "deep" / "nested" / "audio.m4a"
        with patch("subprocess.run", return_value=_proc(returncode=0)):
            extract_audio(src, dst)
        assert dst.parent.is_dir()

    def test_ffmpeg_failure_raises_runtime_error(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        dst = tmp_path / "audio.m4a"
        result = _proc(returncode=1, stderr="line1\nError: no audio stream\n")
        with patch("subprocess.run", return_value=result):
            with pytest.raises(RuntimeError, match="no audio stream"):
                extract_audio(src, dst)

    def test_ffmpeg_failure_empty_stderr_raises_generic_message(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        dst = tmp_path / "audio.m4a"
        with patch("subprocess.run", return_value=_proc(returncode=1, stderr="")):
            with pytest.raises(RuntimeError, match="ffmpeg failed"):
                extract_audio(src, dst)

    def test_ffmpeg_called_with_stream_copy_flag(self, tmp_path):
        src = tmp_path / "v.mp4"
        src.touch()
        dst = tmp_path / "audio.m4a"
        with patch("subprocess.run", return_value=_proc()) as mock_run:
            extract_audio(src, dst)
        args = mock_run.call_args[0][0]
        assert "-c:a" in args
        assert "copy" in args
        assert "-vn" in args

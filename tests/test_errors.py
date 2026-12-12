import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.errors import UserError, classify, message


def _msg(exc):
    return message(exc, classify(exc))


def test_ffmpeg_missing():
    assert "brew install ffmpeg" in _msg(FileNotFoundError(2, "No such file or directory: 'ffmpeg'"))


def test_disk_full():
    assert "disk is full" in _msg(OSError(28, "No space left on device"))


def test_private_video():
    assert "private" in _msg(RuntimeError("ERROR: Private video. Sign in if you've been granted access"))


def test_bad_url():
    assert "video link" in _msg(RuntimeError("ERROR: Unsupported URL: foo"))


def test_no_network():
    assert "Network problem" in _msg(ConnectionError("Max retries exceeded: name resolution failed"))


def test_out_of_memory():
    assert "memory" in _msg(MemoryError())


def test_user_error_passes_through():
    assert _msg(UserError("pick a shorter clip")) == "pick a shorter clip"


def test_unknown_points_to_verbose():
    assert "--verbose" in _msg(ValueError("weird"))


def test_cli_prints_one_line_not_a_trace(tmp_path):
    import subprocess
    root = os.path.join(os.path.dirname(__file__), "..")
    r = subprocess.run([sys.executable, "main.py", "--url", "not a url", "--duration", "5"],
                       cwd=root, capture_output=True, text=True, timeout=120)
    assert r.returncode != 0
    assert "Traceback" not in r.stderr
    assert "Error:" in r.stderr

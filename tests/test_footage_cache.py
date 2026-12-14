import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.sourcing import _probe_clip, prune_cache, shrink_clip


def _make(path, w, h, seconds, rate="30"):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={w}x{h}:r={rate}:d={seconds}",
                    "-c:v", "libx264", "-b:v", "20M", "-pix_fmt", "yuv420p", str(path)], check=True)


def test_big_long_clip_is_scaled_to_cover_the_frame_and_cut(tmp_path):
    clip = tmp_path / "big.mp4"
    _make(clip, 1920, 1080, 8)
    before = clip.stat().st_size
    assert shrink_clip(str(clip), 360, 640, max_seconds=3)
    info = _probe_clip(str(clip))
    assert info["h"] >= 640 and info["w"] >= 360          # still covers the frame, never below it
    assert info["w"] < info["h"]                          # wide clip cropped to the portrait centre
    assert info["dur"] <= 3.2
    assert clip.stat().st_size < before / 3


def test_small_clip_is_left_alone(tmp_path):
    clip = tmp_path / "small.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=360x640:r=30:d=2",
                    "-c:v", "libx264", "-crf", "30", "-pix_fmt", "yuv420p", str(clip)], check=True)
    before = clip.read_bytes()
    assert not shrink_clip(str(clip), 360, 640, max_seconds=40)
    assert clip.read_bytes() == before


def test_corrupt_file_is_kept(tmp_path):
    clip = tmp_path / "bad.mp4"
    clip.write_bytes(b"not a video")
    assert not shrink_clip(str(clip), 360, 640)
    assert clip.read_bytes() == b"not a video"


def test_prune_removes_oldest_first_and_spares_kept(tmp_path):
    old, mid, new = (tmp_path / n for n in ("old.mp4", "mid.mp4", "new.mp4"))
    for i, p in enumerate((old, mid, new)):
        p.write_bytes(b"x" * 1_000_000)
        os.utime(p, (time.time() - 100 + i * 10,) * 2)
    freed = prune_cache(tmp_path, limit_gb=0.0021, keep=[old])   # 2.1 MB allowed, 3 MB present
    assert old.exists()                 # kept even though oldest
    assert not mid.exists()             # next oldest goes
    assert new.exists()
    assert freed == 1_000_000


def test_already_shrunk_wide_clip_is_cropped_further_then_stable(tmp_path):
    clip = tmp_path / "wide.mp4"
    _make(clip, 1280, 720, 3)
    assert shrink_clip(str(clip), 360, 640, max_seconds=40)      # crops the unused sides
    assert not shrink_clip(str(clip), 360, 640, max_seconds=40)  # second pass leaves it alone

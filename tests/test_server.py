"""Server logic: settings, command building, log parsing, history. No network, no pipeline."""

import json
import os
import stat
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from server import history, settings_store
from server.runner import Job, Runner


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(settings_store, "APP_SUPPORT", tmp_path)
    monkeypatch.setattr(settings_store, "SETTINGS_FILE", tmp_path / "settings.json")
    return tmp_path


def test_settings_defaults_and_private_file(store):
    assert settings_store.load()["tiktok_enabled"] is False
    settings_store.update({"tiktok_enabled": True})
    mode = stat.S_IMODE(os.stat(store / "settings.json").st_mode)
    assert mode == 0o600


def test_keys_are_masked_and_mask_means_unchanged(store):
    settings_store.update({"keys": {"footage_pixabay": "abcd1234efgh5678"}})
    pub = settings_store.public(settings_store.load())
    assert pub["keys"]["footage_pixabay"].endswith("5678") and "abcd" not in pub["keys"]["footage_pixabay"]
    assert "accepted_notice" not in pub
    settings_store.update({"keys": {"footage_pixabay": pub["keys"]["footage_pixabay"]}})   # echo of the mask
    assert settings_store.load()["keys"]["footage_pixabay"] == "abcd1234efgh5678"
    assert settings_store.key_env(settings_store.load()) == {"PIXABAY_API_KEY": "abcd1234efgh5678"}


def test_unknown_look_values_are_ignored(store):
    settings_store.update({"look": {"style": "Neon", "mood": "Rain"}})
    look = settings_store.load()["look"]
    assert look["style"] == "Mushaf" and look["mood"] == "Rain"


def make_job(**kw):
    req = {"url": "https://example.com/v", "start": "01:10", "length": "00:58",
           "look": {"style": "Mushaf", "aspect": "Portrait", "background": "Nature footage", "mood": "Rain", "text_theme": "Classic"}}
    req.update(kw)
    return Job(id="run-1", req=req)


def runner():
    r = Runner.__new__(Runner)       # no worker thread needed for pure helpers
    return r


def test_command_never_uploads_and_maps_options(tmp_path):
    cmd = runner()._command(make_job(), tmp_path / "o.mp4")
    assert "--no-upload" in cmd
    assert cmd[cmd.index("--start-time") + 1] == "00:01:10"
    assert cmd[cmd.index("--duration") + 1] == "58"
    assert cmd[cmd.index("--background") + 1] == "ambient" and cmd[cmd.index("--mood") + 1] == "rain"
    assert "--surah" not in cmd


def test_command_with_surah_range_and_video_background(tmp_path):
    job = make_job(surah=67, start_ayah=1, end_ayah=5)
    job.req["look"].update(background="Source video, blurred", style="Word-pop", aspect="Landscape")
    cmd = runner()._command(job, tmp_path / "o.mp4")
    assert cmd[cmd.index("--surah") + 1:cmd.index("--surah") + 6:2] == ["67", "1", "5"]
    assert cmd[cmd.index("--background") + 1] == "video" and "--mood" not in cmd
    assert "word-pop" in cmd and "landscape" in cmd


def test_log_parsing_gives_footage_and_sync_progress():
    r, job = runner(), make_job()
    job.stage = "render"
    r._on_log(job, "    Fetching 12 'ocean' clip(s) from Pixabay (portrait)...")
    for _ in range(3):
        r._on_log(job, "      Downloading Pixabay clip 138588 (sea sunset)...")
    last = job.events[-1]
    assert last["detail"] == "Downloading footage, 3 of 12 clips" and last["pct"] == 12
    job2 = make_job(); job2.stage = "sync"
    r._on_log(job2, "    Heard 16 CTC / 15 Whisper words in 13.1s of audio")
    assert job2.events[-1]["pct"] == 55
    r._on_log(job2, "    Listening (wav2vec2 CTC)...")            # earlier milestone never moves the bar back
    assert job2.events[-1]["pct"] == 55


def test_overall_progress_weights_stages():
    job = make_job()
    job.set_progress("source", 100)
    assert job.overall == 0.05
    job.set_progress("render", 100)
    assert job.overall == 1.0


def test_error_from_log_classifies_detection_failure():
    job = make_job()
    job.log = ["Low confidence (0.24) — audio may be noisy or not Quranic.", "Re-run with --surah / --start-ayah"]
    assert runner()._error_from_log(job)["code"] == "detection_failed"


def test_history_from_qa_and_failed_records(tmp_path):
    qa = {"surah": 32, "ayahs": [15, 16, 17], "audio_seconds": 58.0, "gates": [],
          "warnings": [{"warning": "partial_ayah", "message": "x", "t_s": 24.3}],
          "strip": [{"ref": "32:15", "start_s": 0.0, "end_s": 11.2, "repeat": False},
                    {"ref": "32:16", "start_s": 11.2, "end_s": 24.0, "repeat": False}]}
    (tmp_path / "As-Sajdah_32_15-17.qa.json").write_text(json.dumps(qa))
    (tmp_path / "As-Sajdah_32_15-17.mp4").write_bytes(b"x" * 1000)
    (tmp_path / "run-1.failed.json").write_text(json.dumps(
        {"id": "run-1", "title": "New Video", "ref": "", "error": {"code": "disk_full"}, "started_at": 1.0}))
    jobs = {j["id"]: j for j in history.scan(str(tmp_path))}
    j = jobs["As-Sajdah_32_15-17"]
    assert (j["title"], j["ref"], j["status"], j["text"]) == ("As-Sajdah", "32:15–17", "warn", "Ready · 1 warning")
    assert j["ticks"] == [{"t": 24.3, "kind": "w"}] and len(j["durs"]) == 2
    assert jobs["run-1"]["status"] == "fail" and jobs["run-1"]["text"] == "Failed · Disk full"


def test_live_job_is_not_listed_twice(tmp_path, monkeypatch):
    """While a job renders its .qa.json already exists; the list must show it once."""
    from server import app as srv

    (tmp_path / "run-1.qa.json").write_text(json.dumps({"surah": 112, "ayahs": [1], "gates": [], "warnings": [], "strip": []}))
    monkeypatch.setattr(srv.settings_store, "load", lambda: {"output_dir": str(tmp_path)})
    fake = Job(id="run-1", req={}, state="running")
    monkeypatch.setattr(srv.runner, "live", lambda: [fake])
    ids = [j["id"] for j in srv.jobs()]
    assert ids == ["run-1"]


# ── upload gates (the uploader itself must never run in tests) ──────────────
@pytest.fixture
def upload_env(tmp_path, monkeypatch):
    from fastapi import HTTPException

    from server import app as srv

    def boom(*a, **k):
        raise AssertionError("uploader must not be called in tests")

    monkeypatch.setattr("modules.uploader.upload_to_tiktok", boom)
    cfg = {"output_dir": str(tmp_path), "tiktok_enabled": True}
    monkeypatch.setattr(srv.settings_store, "load", lambda: cfg)
    monkeypatch.setattr(srv.checks, "integrity", lambda: {"ok": True, "current": "x", "recorded": "x"})
    qa = {"surah": 112, "ayahs": [1], "gates": [], "warnings": [], "strip": [], "upload_allowed": True, "text_sha256": "x"}
    (tmp_path / "v.qa.json").write_text(json.dumps(qa))
    (tmp_path / "v.mp4").write_bytes(b"x")
    return srv, cfg, tmp_path, qa, HTTPException


def _try(srv, **body):
    return srv.upload("v", srv.UploadIn(**body))


def test_upload_refused_when_turned_off_in_settings(upload_env):
    srv, cfg, _, _, HTTPException = upload_env
    cfg["tiktok_enabled"] = False
    with pytest.raises(HTTPException) as e:
        _try(srv, confirmed=True)
    assert e.value.status_code == 403


def test_upload_needs_explicit_confirmation_and_valid_privacy(upload_env):
    srv, _, _, _, HTTPException = upload_env
    with pytest.raises(HTTPException) as e:
        _try(srv, confirmed=False)
    assert e.value.status_code == 400
    with pytest.raises(HTTPException) as e:
        _try(srv, confirmed=True, privacy="friends")
    assert e.value.status_code == 422


def test_upload_refused_for_a_blocked_video(upload_env):
    srv, _, tmp_path, qa, HTTPException = upload_env
    qa["upload_allowed"] = False
    (tmp_path / "v.qa.json").write_text(json.dumps(qa))
    with pytest.raises(HTTPException) as e:
        _try(srv, confirmed=True)
    assert e.value.status_code == 409 and "blocking" in e.value.detail


def test_upload_refused_when_text_integrity_fails(upload_env, monkeypatch):
    srv, _, _, _, HTTPException = upload_env
    monkeypatch.setattr(srv.checks, "integrity", lambda: {"ok": False, "current": "y", "recorded": "x"})
    with pytest.raises(HTTPException) as e:
        _try(srv, confirmed=True)
    assert e.value.status_code == 409 and "checksum" in e.value.detail


def test_upload_refused_when_text_changed_since_the_video_was_made(upload_env, monkeypatch):
    srv, _, _, _, HTTPException = upload_env
    monkeypatch.setattr(srv.checks, "integrity", lambda: {"ok": True, "current": "NEW", "recorded": "NEW"})
    with pytest.raises(HTTPException) as e:
        _try(srv, confirmed=True)
    assert e.value.status_code == 409 and "updated" in e.value.detail


def test_upload_rejects_path_tricks(upload_env):
    srv, _, _, _, HTTPException = upload_env
    with pytest.raises(HTTPException) as e:
        srv.upload("../etc/passwd", srv.UploadIn(confirmed=True))
    assert e.value.status_code == 404


def test_command_carries_new_mood_and_text_theme(tmp_path):
    job = make_job()
    job.req["look"].update(mood="Waterfall", text_theme="Night Blue")
    cmd = runner()._command(job, tmp_path / "o.mp4")
    assert cmd[cmd.index("--mood") + 1] == "waterfall"
    assert cmd[cmd.index("--text-theme") + 1] == "nightblue"


def test_ui_choices_come_from_the_pipeline_and_round_trip_to_its_keys():
    """Labels the UI shows must lower-case into real moods and theme keys (no drift, no typos)."""
    import yaml

    from modules.ayah_layer import TEXT_THEMES
    from server import looks

    cfg = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "..", "config.yaml")))
    assert {looks.key(m) for m in looks.payload()["moods"]} == set(cfg["sourcing"]["moods"]) | {"auto"}
    assert {t["id"] for t in looks.text_themes()} >= set(TEXT_THEMES)
    assert all(looks.key(t["label"]) == t["id"] for t in looks.text_themes())      # "Night Blue" -> nightblue
    assert settings_store.LOOK_CHOICES["mood"] == set(looks.payload()["moods"])
    assert all(t["color"].startswith("#") and t["accent"].startswith("#") for t in looks.text_themes())
    assert set(looks.payload()["bright_moods"]) <= set(looks.payload()["moods"])


def test_text_theme_is_a_saved_default_look(store):
    settings_store.update({"look": {"text_theme": "Gold", "mood": "Desert"}})
    look = settings_store.load()["look"]
    assert look["text_theme"] == "Gold" and look["mood"] == "Desert"
    settings_store.update({"look": {"text_theme": "Neon"}})            # unknown values are ignored
    assert settings_store.load()["look"]["text_theme"] == "Gold"

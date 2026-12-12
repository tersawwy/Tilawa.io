"""Pinned Hugging Face revisions: the exact model files the sync benchmark was run with.

A model repo can change under the same name; pinning keeps results reproducible.
To move to a new revision: update the hash, then re-run `python tests/bench_sync.py`
and compare with the old numbers before committing.
Custom models set in config.yaml (sync.ctc_model / sync.asr_model) are not pinned.
"""

REVISIONS = {
    "jonatasgrosman/wav2vec2-large-xlsr-53-arabic": "af46c2d8531b8dcbb5e23b952f739b372c2e5d2d",
    "tarteel-ai/whisper-base-ar-quran": "fa07a8388b0a3969473357a48146320dd8cfbd36",
    "openai/whisper-base": "e37978b90ca9030d5170a5c07aadb050351a65bb",
}


def revision(repo: str):
    """Pinned commit for a known repo, else None (= latest)."""
    return REVISIONS.get(repo)

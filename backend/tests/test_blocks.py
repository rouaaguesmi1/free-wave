"""Block processing must not change results: tiny blocks on short signals vs. one piece."""

import numpy as np
import pytest
import soundfile as sf

from app.engines.signal import analysis, blocks, decode
from app.engines.transcription import theory
from app.engines.pitch.pyin import raw_f0
from tests.conftest import SR, melody, tone


@pytest.fixture
def small_blocks(monkeypatch):
    def use():
        monkeypatch.setattr(blocks, "BLOCK_S", 2.0)
        monkeypatch.setattr(blocks, "PAD_S", 1.0)
    return use


def _signal():
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731
    pads = np.concatenate([sum(tone(hz(m), 2.0, amp=0.2, harmonics=4) for m in ch)
                           for ch in ([48, 52, 55], [45, 48, 52], [41, 45, 48], [43, 47, 50])])
    tune = melody([72, 74, 76, 72, 69, 72, 76, 74, 72, 69, 65, 69, 71, 74, 79, 77], note_s=0.45, gap_s=0.05)
    n = min(pads.size, tune.size)
    return (pads[:n] + tune[:n]).astype(np.float32)


def test_plan_covers_every_frame_once():
    n, hop = SR * 7 + 123, 512
    frames = [f for f0, f1, _, _ in blocks.plan(n, SR, hop, 2.0, 1.0) for f in range(f0, f1)]
    assert frames == list(range(1 + n // hop))


def test_frame_features_match_unblocked(small_blocks):
    x = _signal()
    whole = analysis._features_block(x, SR)
    small_blocks()
    parts = blocks.map_frames(lambda y: analysis._features_block(y, SR), x, SR, analysis.HOP)
    names = ["rms", "centroid", "bandwidth", "contrast", "flatness", "zcr", "onset"]
    for name, a, b in zip(names, whole, parts):
        assert a.shape == b.shape, name
        if name in ("contrast", "onset"):  # librosa floors these 80 dB below the block's own peak
            assert np.mean(np.abs(a - b)) < 0.01 * np.mean(np.abs(a)), name
        else:
            assert np.array_equal(a, b), name


def test_chroma_and_melody_removal_match_unblocked(small_blocks):
    x = _signal()
    raw = raw_f0(x, SR)
    whole_chroma, whole_acc = theory.chroma(x, SR), theory.remove_melody(x, SR, raw.f0, raw.frame_rate)
    small_blocks()
    chroma, acc = theory.chroma(x, SR), theory.remove_melody(x, SR, raw.f0, raw.frame_rate)
    assert chroma.shape == whole_chroma.shape
    assert np.abs(chroma - whole_chroma).mean() < 0.02
    assert acc.size == whole_acc.size
    assert np.sqrt(np.mean((acc - whole_acc) ** 2)) < 0.02 * np.sqrt(np.mean(whole_acc**2))


def test_pitch_track_matches_unblocked(small_blocks):
    x = melody([60, 62, 64, 65, 67, 69, 71, 72] * 2)
    whole = raw_f0(x, SR)
    small_blocks()
    part = raw_f0(x, SR)
    assert part.f0.shape == whole.f0.shape
    both = np.isfinite(whole.f0) & np.isfinite(part.f0)
    assert both.sum() > 0.9 * np.isfinite(whole.f0).sum()
    assert np.nanmax(np.abs(1200 * np.log2(part.f0[both] / whole.f0[both]))) < 5  # cents


def test_long_spectrogram_is_pooled_not_truncated(small_blocks):
    small_blocks()
    x = _signal()
    full = analysis._stft_db(x)
    pooled = analysis.stft_db(x, SR, max_frames=100)
    assert pooled.shape[0] == full.shape[0] and pooled.shape[1] <= 100
    assert abs(float(pooled.max()) - float(full.max())) < 0.5  # peaks survive pooling


def test_streamed_decode_matches_whole_file(tmp_path, monkeypatch):
    t = np.arange(SR * 5) / SR
    stereo = np.stack([np.sin(2 * np.pi * 440 * t), 0.5 * np.sin(2 * np.pi * 660 * t)], axis=1).astype(np.float32)
    path = tmp_path / "long.wav"
    sf.write(path, stereo, 44100)  # labelled 44.1 kHz: resampled to SR on decode
    whole = decode.decode_file(path, SR)
    monkeypatch.setattr(decode, "STREAM_BLOCK_S", 1.0)
    streamed = decode.decode_file(path, SR)
    assert streamed.channels == 2 and streamed.duration_s == pytest.approx(whole.duration_s)
    assert abs(streamed.samples.size - whole.samples.size) <= 1
    n = min(streamed.samples.size, whole.samples.size)
    assert np.max(np.abs(streamed.samples[:n] - whole.samples[:n])) < 1e-3


def test_transcription_matches_unblocked(small_blocks):
    """Melody, accompaniment and chords from 2-second blocks equal those from one piece."""
    from tests.test_music import _melody_and_accompaniment

    x = _signal()
    whole_mel, whole_acc = _melody_and_accompaniment(x)
    small_blocks()
    mel, acc = _melody_and_accompaniment(x)
    assert [n.midi for n in mel] == [n.midi for n in whole_mel]
    key = lambda ns: sorted((n.midi, round(n.start_s * 4)) for n in ns if n.end_s - n.start_s > 0.3)  # noqa: E731
    assert key(acc) == key(whole_acc)


def test_blocked_welch_matches_scipy(monkeypatch):
    from scipy import signal as sps

    x = _signal()
    f, p = sps.welch(x, fs=SR, window="hann", nperseg=4096, nfft=8192, scaling="spectrum")
    monkeypatch.setattr(blocks, "BLOCK_S", 1.0)
    fb, pb = blocks.welch(x, SR, nperseg=4096, nfft=8192)
    assert np.array_equal(f, fb)
    strong = p > p.max() * 1e-3
    assert np.max(np.abs(10 * np.log10(pb[strong] / p[strong]))) < 0.5  # dB


def test_blocked_reductions_match_whole_signal(monkeypatch):
    """Loudness and the timbre envelope are computed piecewise in float64 without a full copy."""
    from app.engines.instruments import timbre

    monkeypatch.setattr(blocks, "BLOCK_S", 1.0)
    x = np.random.default_rng(3).normal(0, 0.2, SR * 100 + 123).astype(np.float32)
    assert blocks.mean_square(x, SR) == pytest.approx(float(np.mean(x.astype(np.float64) ** 2)), rel=1e-12)
    assert blocks.mean_square(np.zeros(0, np.float32), SR) == 0.0
    n = x.size // timbre.ENV_HOP
    whole = np.sqrt((x[: n * timbre.ENV_HOP].reshape(n, -1).astype(np.float64) ** 2).mean(axis=1))
    np.testing.assert_allclose(timbre._envelope(x), whole, rtol=1e-12)


def test_blocked_tempogram_matches_librosa(small_blocks):
    """The global tempo of a long recording is read from a block-averaged tempogram."""
    import librosa

    clicks = np.zeros(SR * 40, dtype=np.float32)
    period = int(SR * 60 / 100)  # 100 BPM
    for k in range(0, clicks.size - 400, period):
        clicks[k:k + 400] += np.hanning(400).astype(np.float32)
    env = librosa.onset.onset_strength(y=clicks, sr=SR, hop_length=theory.HOP)
    win = librosa.time_to_frames(theory.TEMPO_AC_S, sr=SR, hop_length=theory.HOP).item()
    whole = librosa.feature.tempogram(onset_envelope=env, sr=SR, hop_length=theory.HOP, win_length=win)
    np.testing.assert_allclose(theory.mean_tempogram(env, SR)[:, 0], whole.mean(axis=1), rtol=1e-5, atol=1e-6)
    tempo, _beats = theory.estimate_tempo(clicks, SR, onset_env=env)
    assert tempo is not None and abs(tempo.bpm - 100) < 1.5


def test_one_hpss_pass_gives_harmonic_part_and_percussive_ratio(small_blocks):
    import librosa

    from app.engines.instruments import timbre

    x = melody([60, 64, 67, 72, 67, 64, 60, 55], note_s=0.6)
    x[:: SR // 4] += 0.8  # clicks: some percussive energy
    harmonic, ratio = timbre.harmonic_and_percussive_ratio(x, SR)
    expected = blocks.map_samples(lambda y, _: librosa.effects.harmonic(y), x, SR, theory.HOP)
    np.testing.assert_allclose(harmonic, expected, atol=1e-5)
    assert ratio == pytest.approx(timbre.percussive_ratio(x), abs=0.01)

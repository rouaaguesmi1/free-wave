import base64

import numpy as np
import pytest

from app.engines.signal import analysis
from tests.conftest import SR, tone


def test_spectrum_peak_matches_sine_frequency():
    x = tone(440.0, 2.0, amp=1.0)
    spec = analysis.spectrum(x, SR, peaks=3)
    top = max(spec["peaks"], key=lambda p: p["magnitude_db"])
    assert top["frequency_hz"] == pytest.approx(440.0, abs=0.5)
    assert top["note"] == "A4"
    assert top["magnitude_db"] == pytest.approx(0.0, abs=1.0)  # full-scale sine ≈ 0 dBFS


@pytest.mark.parametrize("freq", [110.0, 261.63, 1000.0, 3520.0])
def test_spectrum_peak_various_frequencies(freq):
    spec = analysis.spectrum(tone(freq, 1.0), SR, peaks=1)
    assert spec["peaks"][0]["frequency_hz"] == pytest.approx(freq, rel=0.002)


def test_spectrum_two_tones_both_found():
    x = tone(300.0, 2.0) + tone(1200.0, 2.0, amp=0.25)
    freqs = sorted(p["frequency_hz"] for p in analysis.spectrum(x, SR, peaks=2)["peaks"])
    assert freqs == [pytest.approx(300.0, abs=1), pytest.approx(1200.0, abs=1)]


def test_spectrum_time_window():
    x = np.concatenate([tone(220.0, 1.0), tone(880.0, 1.0)])
    late = analysis.spectrum(x, SR, start_s=1.2, end_s=1.9, peaks=1)
    assert late["peaks"][0]["frequency_hz"] == pytest.approx(880.0, abs=3)


def test_waveform_envelope_bounds():
    x = tone(100.0, 1.0, amp=0.8)
    env = analysis.waveform_envelope(x, SR, 200)
    assert env["points"] == 200
    assert max(env["max"]) == pytest.approx(0.8, abs=0.01)
    assert min(env["min"]) == pytest.approx(-0.8, abs=0.01)
    assert env["duration_s"] == pytest.approx(1.0)


def test_stft_peak_and_level():
    db = analysis.stft_db(tone(1000.0, 1.0, amp=1.0))
    mid = db[:, db.shape[1] // 2]
    peak_bin = int(np.argmax(mid))
    assert peak_bin * SR / analysis.N_FFT == pytest.approx(1000.0, abs=SR / analysis.N_FFT)
    assert mid[peak_bin] == pytest.approx(0.0, abs=1.5)


def test_spectrogram_image_shape_and_encoding():
    x = tone(500.0, 3.0)
    img = analysis.spectrogram_image(analysis.stft_db(x), SR, 3.0, max_frames=100, n_bins=64)
    assert (img.n_freq, img.n_time) == (64, 100)
    payload = analysis.spectrogram_payload(img, "log")
    assert len(base64.b64decode(payload["data"])) == 64 * 100
    # The brightest row must be the one nearest 500 Hz.
    arr = np.frombuffer(img.data, dtype=np.uint8).reshape(64, 100)
    row = int(np.argmax(arr[:, 50]))
    assert img.frequencies_hz[row] == pytest.approx(500.0, rel=0.08)


def test_frame_features_sane():
    feats = analysis.frame_features(tone(440.0, 2.0, amp=0.5), SR)
    assert feats.spectral_centroid.mean == pytest.approx(440.0, rel=0.15)
    assert feats.integrated_rms_dbfs == pytest.approx(20 * np.log10(0.5 / np.sqrt(2)), abs=0.5)
    assert len(feats.rms_energy.values) <= 1000
    assert feats.spectral_flatness.mean < 0.01  # a pure tone is the opposite of noise


def test_noise_is_flat():
    rng = np.random.default_rng(0)
    feats = analysis.frame_features(rng.uniform(-0.5, 0.5, SR * 2).astype(np.float32), SR)
    assert feats.spectral_flatness.mean > 0.3

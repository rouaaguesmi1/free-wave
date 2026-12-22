# Signal processing

How each number in the USR is computed, and where each method stops being trustworthy. Code references are to `backend/app/engines/`.

All analysis runs on a mono signal resampled to 22 050 Hz (`ANALYSIS_SR`); the original file is kept untouched for playback and export. Frame hop is 512 samples (23.2 ms) throughout, so every framewise series lines up.

## Decoding (`signal/decode.py`)

`soundfile` (libsndfile) reads WAV, FLAC, OGG and MP3; anything else falls back to librosa's decoder (FFmpeg). Channels are averaged to mono and resampled with soxr. Files longer than a minute are read in 60-second blocks with half a second of overlap, each downmixed and resampled on its own, so the full-rate multichannel signal is never held in memory. Uploads over `MAX_UPLOAD_MB` or `MAX_DURATION_S` are rejected before analysis.

## Long recordings (`signal/blocks.py`)

Frame-local analyses (STFT features, pYIN, HPSS, CQT chroma, melody removal, multi-pitch NMF, Welch averaging) need memory in proportion to the recording's length. Each runs over 60-second blocks padded with 4 s of real signal on both sides, keeping only each block's centre; block edges fall on the frame hop, so frame *k* of the stitched result is frame *k* of the whole file. The padding absorbs window edges, HPSS median filters and pYIN's Viterbi warm-up. Recordings shorter than one block are processed in one piece, exactly as before.

Tests run every blocked step with 2-second blocks against the unblocked result: features, chroma, melody removal and transcription come out identical, the pitch track within 5 cents. Spectral contrast and onset strength differ by under 1 % on average, because librosa floors them 80 dB below the block's own peak. Spectral separation streams the same way, straight into the stem WAV files.

Global quantities are reduced block by block instead of over a whole-signal copy:

- **Tempo.** librosa reads the global tempo from the time-averaged tempogram, but builds the whole tempogram and its FFT first: about 2 GB for an hour. Free-Wave averages the tempogram per block (padded by more than half its 8.9 s window, so every column is exact) and hands the result and the BPM to the beat tracker. A test checks the averaged tempogram against librosa's.
- **Loudness and the timbre envelope** accumulate x² in float64 one block at a time.
- **HPSS once.** The harmonic signal (for key, chords and accompaniment) and the percussive-energy ratio come from the same HPSS pass. HPSS had been run twice, which was a quarter of the analysis time on long files.

What still grows with length: the signals the musical stage keeps whole (the input, its harmonic part and the melody-removed part, 317 MB each per hour at 22.05 kHz) and the time, roughly 0.1 s of engine time per second of audio.

Measured on a laptop CPU with a mixed recording (melody, pads, bass, drums): see the [roadmap](roadmap.md#longer-recordings) for the numbers.

## Signal (`signal/analysis.py`)

**Waveform view.** Per-pixel-column min, max and RMS envelopes, so an hour-long file draws in a few thousand points without aliasing away its peaks.

**Spectrum.** Welch's method: Hann windows of up to 8192 samples, averaged over the file (or over a ±250 ms window around the playhead). Scaled so a full-scale sine reads 0 dBFS. Peaks are located by parabolic interpolation on the dB spectrum, which recovers a 440 Hz tone to within ~0.1 Hz despite 2.7 Hz bins. A peak is a frequency, not necessarily a note: harmonics of one note are peaks too.

**Spectrogram.** STFT with a 2048-sample Hann window, normalised like the spectrum, shipped to the browser as an 8-bit image (−100…0 dB) on a linear or logarithmic frequency axis.

**Features.** RMS, spectral centroid, bandwidth, contrast, flatness, zero-crossing rate and onset strength per frame; integrated level in dBFS; dynamic range as the spread between the 95th and 10th percentile of framewise level over non-silent frames.

## Pitch (`pitch/pyin.py`, `pitch/notes.py`)

**f0 tracking.** pYIN (probabilistic YIN) from 65.4 Hz (C2) to 2093 Hz (C7). Gives f0 and a voicing probability per frame. It assumes one pitch at a time: in a chord it reports the most salient one, and occasionally a chord's virtual fundamental (C3+E3+G3 can read as C2).

**Harmonic series.** From the median f0, the spectrum is searched near each k·f0 (±3 %); measured frequency and level relative to the fundamental are reported. For an ideal sawtooth the levels come out at −20·log10(k) dB within 1 dB.

**Notes and cents.** Equal temperament, A4 = 440 Hz: `midi = 69 + 12·log2(f/440)`, cents = 100 × the fractional part. Names use sharps unless the estimated key is written with flats.

## Notes (`transcription/segment.py`)

1. Median- and mode-filter the f0 track (in semitones) to remove vibrato, jitter and single-frame octave jumps.
2. Group consecutive voiced frames with the same rounded MIDI number.
3. Split a group where an onset is detected *and* the energy dips and then rises again by more than 1.26× (a re-attack). Onsets within 100 ms of each other count once, and onsets within 100 ms of a note's edge are ignored, because detectors fire twice per attack and in the previous note's release.
4. Drop notes shorter than 60 ms. Velocity comes from the note's RMS; confidence from its voicing probability.
5. Move each note's start back to the detected onset just before it (at most 200 ms, never into the previous note). In a mix, pYIN only commits to a pitch once the note dominates, 80–240 ms after the attack when drums and pads mask it.

This is the **melody**: one line, the most salient pitch at each moment. Limits: fast legato on the same pitch with no level dip merges into one note, and in a very dense mix pYIN can lock onto a loud accompaniment instead of the tune (pure-tone test signals with a melody only twice as loud as three-note pads do this).

## Accompaniment notes (`transcription/polyphony.py`)

Everything sounding under the melody (chords, pads, bass) is read from the same melody-removed signal as the chords (see step 1 under Chords):

1. **Semitone spectrum.** A constant-Q transform with 3 bins per semitone from E1, the centre bin on each semitone, max-pooled to one value per semitone.
2. **Harmonic templates.** Each candidate pitch E1–C7 is a fixed comb of its first 10 harmonics at 1/h. Each frame is explained as a non-negative mix of combs (NMF with fixed templates, KL divergence, 60 multiplicative updates). A note's upper harmonics are explained by the note itself, so C3's second harmonic does not become a C4.
3. **Tracking.** A pitch sounds where its activation reaches 22 % of the piece's loud frames and 25 % of its own frame and it is a peak along the pitch axis; it keeps sounding down to 12 % (hysteresis). Notes under 150 ms are dropped, re-attacks split a held pitch, and each start moves to the nearest detected attack within 200 ms (low notes need long CQT windows, which smear their onsets).
4. **Clean-up.** Frames where the accompaniment is more than 18 dB below the full signal are skipped, so a solo line adds nothing. A note is dropped if it repeats the melody's pitch class within an octave, including the melody's 250 ms release tail; if it is a weaker note 12, 19 or 24 semitones above an overlapping one (an overtone); or if it sits inside the 0.2 s analysis window around a melody note change (that change, smeared).

On the bundled examples (frame-level, against the generating notes): the strings-and-flute progression scores precision 0.93 and recall 0.99; the mix with bass and drums 0.88 and 0.87; the solo scale and the A440 tone produce no accompaniment notes. Every note carries `voice: "melody"` or `"accompaniment"`.

Limits: it is signal processing, not a trained model. Dense, reverberant mixes add or miss inner voices, octave doublings of a stronger note are treated as overtones, and an instrument whose harmonics fall much more slowly than 1/h can produce a ghost an octave up. The Music Studio editor exists for exactly these cases.

## Tempo, key and chords (`transcription/theory.py`)

**Tempo.** librosa's beat tracker on the onset-strength envelope. Its tempo is quantised to whole frames (at this hop, 120 BPM reads as 123.05), so the reported BPM is refined by fitting a straight line through the tracked beat times. Confidence combines beat regularity and how pulsed the onset envelope is. Recordings under 2 s get no tempo.

**Key.** Energy-weighted mean chroma (CQT) of the harmonic component (HPSS), correlated with the Krumhansl–Kessler profiles in all 24 keys. No key is reported when the chroma is flat, when fewer than three pitch classes reach 30 % of the strongest, or when the recording is at least 85 % percussive by energy. Relative major/minor pairs share most of their notes, so they are often each other's first alternative.

**Chords.** Read from the accompaniment, per beat:

1. Notch the tracked melody out of the harmonic component: in an STFT, zero every bin within ±40 cents (at least ±2 bins) of each harmonic of the f0, for frames where the f0 really sounds (energy at f0 within 20 dB of the frame's strongest bin, which skips virtual fundamentals). The f0 is carried 60 ms into unvoiced attack and release frames.
2. Compute chroma of what remains. If it is more than 18 dB below the full signal in a beat, that beat holds a single line: no chord (`N`).
3. Otherwise score `accompaniment chroma + 0.35 × full chroma` against major, minor, dominant-7th, major-7th, minor-7th, diminished, augmented and sus4 templates in all 12 roots (simple triads win ties). Flat chroma, a lone pitch class, or a best score under 0.55 give `N`.
4. Merge consecutive identical labels.

Without step 1, a melody louder than its accompaniment dominates every beat's chroma and the chord underneath is lost.

## Score export (`transcription/musicxml.py`, `midi.py`)

MIDI is written as a type-1 file at the estimated tempo. MusicXML is quantised to 16th notes in 4/4:

- The onsets' systematic lag behind the grid (circular mean of their 16th-note phase) is removed before rounding. Detected attacks trail the real ones by 30–50 ms, which at 120 BPM is a third of a 16th.
- A gap of one 16th or less between notes (or before the final barline) is articulation and is held, not written as a rest.
- Notes crossing a barline are tied; the key signature comes from the estimated key; the clef from the median pitch.
- With accompaniment, the part becomes a grand staff: the melody on the upper staff, the accompaniment on the lower one as chords. The lower timeline is cut wherever a note starts or ends; each slice holds the pitches sounding in it, and a pitch held across a cut is tied. Chord tones struck a few milliseconds apart, or released unevenly, are snapped within a 16th to the nearest chord change or barline, so the staff shows the changes rather than slivers. A release that rings up to an 8th past the next chord change or barline ends on it (accompaniment tails last about 0.25 s); a short note struck on a change keeps its length.
- Note lists without voices (a polyphonic MIDI file, hand-made chords) are split by the skyline rule: a note held mostly under a higher one goes to the accompaniment.

## Synthesis (`wave/synth.py`)

Waves are built from Fourier series: a square wave is odd harmonics at 1/k, a sawtooth every harmonic at 1/k, a triangle odd harmonics at 1/k² with alternating sign. Series are band-limited below Nyquist, so they never alias. Instrument presets (sine, organ, piano, strings, flute, pluck) add an ADSR envelope; pluck uses Karplus–Strong. Rendered audio is normalised to −1 dBFS.

In the browser, the Wave Lab builds the same series as Web Audio `PeriodicWave`s with normalisation disabled. Phase is encoded as `real = a·sin φ`, `imag = a·cos φ`, so two equal waves at 180° cancel exactly.

## Timbre and instruments (`instruments/timbre.py`)

Measured only on clear notes (at least 150 ms, confidence at least 0.3):

- **Envelope.** Attack from 10 % to 90 % of peak; decay to the sustain level; release only when a note rings for 1.5 s with nothing after it, otherwise `null`.
- **Harmonic fingerprint.** Per-note FFT around each of the first 10 harmonics with parabolic interpolation; median across notes, floored at −80 dB.
- **Inharmonicity.** Mean deviation of measured partials from exact multiples, in cents. Pianos stretch; synthesizers are exact.
- **Vibrato.** Inside notes of at least 0.45 s, detrended pitch; reported if its depth is at least 8 cents in at least a third of those notes.
- **Percussive ratio.** Share of energy in the HPSS percussive component.

Families are scored by transparent weighted rules over these numbers, each rule contributing a line of evidence. Pitched families need a voiced recording; voice needs vibrato. Confidence is capped at 0.75. This is a description of timbre, not a trained classifier, and a synthesised flute can honestly score as "synthesizer".

## Separation (`separation/separate.py`)

**Spectral (built in).** HPSS with soft masks gives harmonic and percussive stems; the harmonic part is then split into bass (< 250 Hz) and melodic (250 Hz–6 kHz) bands. Processed in 20 s chunks with 1 s overlap. It separates kinds of sound and frequency ranges, not instruments.

**Demucs (optional).** Run as a subprocess when installed (`requirements-ml.txt`); returns vocals, drums, bass and other.

## Mood (`emotion/mood.py`)

Valence leans on mode (major positive, minor negative, weighted by key confidence), brightness and tempo, minus tension (tense chords, noisiness, minor mode); arousal on loudness, tempo, onset density and brightness. Eight 0–1 dimensions and a label from the valence/arousal quadrant, computed for the whole file and for 3 s windows. Confidence is capped at 0.7. It describes acoustic character associated with moods, not what a listener feels.

## Visual mapping (`visualization/mapping.py`)

Hue from the key's position on the circle of fifths (relative minor opposite its major), saturation from energy, lightness from brightness, pulse from tempo, turbulence from tension and intensity, particle count from energy, geometry from the dominant character.

## Voice (`voice/analysis.py`)

All of it runs on the existing pYIN track and a 10 ms intensity envelope (40 ms frames); nothing here infers anything about the speaker.

- **Phrases and pauses.** A frame is silent when it is 25 dB below the loud end of the recording (95th percentile), or a quarter of the way up from its quiet end, whichever is higher, and never above -70 dBFS of absolute silence. Silences of 0.25 s or more are pauses; sounding runs of 0.2 s or more are phrases.
- **Phrase endings.** The last voiced stretch of each phrase, at least 0.15 s and at most 0.5 s, gets a straight-line fit in semitones after a 3-frame median filter. A slope of 4 st/s or more and a change of at least 1 st marks it rising or falling, otherwise level. A fixed 0.5 s window was tried first and called an English question falling, because it reached back into the stressed syllable before the final rise.
- **Speaking pitch.** Median, 5th and 95th percentile and standard deviation (in semitones) of the voiced frames inside phrases; the percentiles keep a few octave errors from stretching the range.
- **Speaking rate.** Syllable nuclei are peaks of the intensity envelope in voiced frames, at least 2 dB above their surroundings and 70 ms apart (after de Jong & Wempe, 2009). Articulation rate divides them by speaking time, speech rate by the whole span. Expect an error of about 10 to 20 %; on the English test clip it counted 42 syllables against 42 by hand.
- **Formants.** Clear vowel frames (voiced, pYIN probability above 0.5, within 15 dB of the loud end) are resampled to 11.025 kHz, pre-emphasised, Hamming-windowed over 25 ms, and fitted with order-10 LPC; the roots with a bandwidth under 400 Hz, between 90 Hz and 5 kHz, are the formants. At most 2000 frames are fitted. Tests on a synthetic source-filter voice recover /ɑ/ within 8 % and /i/ within 15 %.

## Speech (`speech/whisper.py`)

Whisper through faster-whisper: CTranslate2, int8 on the CPU, beam size 5, a voice-activity filter, and word timestamps. Segment confidence is `exp(avg_logprob)`; word confidence is Whisper's word probability. Measured with the base model on this laptop: 1.5 s for 12.6 s of English (word-perfect on a synthetic voice), about 0.12 s per second of audio once the model is loaded. On the French test clip base got most words but misheard some ("une honte de pression" for "une onde de pression"); small is the model offered for languages other than English, about three times slower (not measured here). Pieces Whisper splits off a word (`l` + `'heure`, `Est` + `-ce`) are joined again for display.

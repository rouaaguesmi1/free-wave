"""Note events → MusicXML 4.0 (score-partwise), for display (OSMD) and download.

The score is laid on a grid that knows the meter:

* **Divisions.** 12 per quarter note, so one score holds 16ths (3) and 8th-note triplets (4).
* **Bars.** The time signature comes from the analysis (3/4, 4/4, 6/8, 9/8; 4/4 when there is
  none), and bar 1 starts on the detected first downbeat. Music before it becomes a pickup bar.
* **Snapping.** Each beat is snapped on its own: to 16ths, or to 8th-note triplets when its
  onsets fall on thirds of the beat. Compound meters (6/8, 9/8) use 16ths of the dotted beat,
  so their groups of three are plain 8ths. Triplets are written with ``time-modification`` and
  a tuplet bracket over the beat.

Durations that do not fit one note value, or that cross a barline, become tied notes.

* The **melody** is one line on the upper staff: when its notes overlap, the earlier note is
  cut at the next onset.
* The **accompaniment**, when there is one, goes on a second staff as chords: the timeline is
  cut wherever a note starts or ends, each slice holds the pitches sounding in it, and a
  pitch held across a cut is tied.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

import numpy as np

from app.engines.transcription.meter import BINARY, ON_BEAT_FRAC, TERNARY, VOTE_MARGIN
from app.engines.transcription.timeline import NoteIndex, nearest
from app.schemas.usr import Meter, NoteEvent

DIVISIONS = 12  # per quarter note: a 16th is 3, an 8th-note triplet 4
WHOLE = 4 * DIVISIONS
STEP = 3  # the straight grid: one 16th
TRIPLET_STEP = 4  # one 8th-note triplet
THIRD_TOLERANCE = 0.05  # of a beat: an onset this close to a third makes a triplet possible
RELEASE_TAIL_DIV = 6  # an 8th: accompaniment releases ring on about this long
NOTE_VALUES = [  # (divisions, type, dotted)
    (48, "whole", False), (36, "half", True), (24, "half", False), (18, "quarter", True),
    (12, "quarter", False), (9, "eighth", True), (6, "eighth", False), (3, "16th", False),
]
TRIPLET_VALUES = {4: "eighth", 8: "quarter"}  # inside a triplet beat (3 in the time of 2)
BEAT_UNITS = {1: "whole", 2: "half", 4: "quarter", 8: "eighth", 16: "16th"}
SHARP_SPELL = [("C", 0), ("C", 1), ("D", 0), ("D", 1), ("E", 0), ("F", 0), ("F", 1), ("G", 0), ("G", 1),
               ("A", 0), ("A", 1), ("B", 0)]
FLAT_SPELL = [("C", 0), ("D", -1), ("D", 0), ("E", -1), ("E", 0), ("F", 0), ("G", -1), ("G", 0), ("A", -1),
              ("A", 0), ("B", -1), ("B", 0)]
_PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
       "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def key_fifths(tonic: str | None, mode: str | None) -> int:
    if not tonic or tonic not in _PC:
        return 0
    pc = _PC[tonic]
    if mode == "minor":
        pc = (pc + 3) % 12  # relative major
    fifths = (pc * 7) % 12
    if fifths > 6:
        fifths -= 12
    if fifths == 6 and "b" in tonic:  # Gb major / Eb minor spelled with flats
        fifths = -6
    return fifths


@dataclass(frozen=True)
class TimeSignature:
    numerator: int = 4
    denominator: int = 4

    @property
    def compound(self) -> bool:
        return self.denominator == 8 and self.numerator % 3 == 0 and self.numerator >= 6

    @property
    def beat_div(self) -> int:
        """Divisions in one felt beat: a dotted quarter in 6/8, the denominator's note otherwise."""
        return 3 * WHOLE // 8 if self.compound else WHOLE // self.denominator

    @property
    def beats_per_bar(self) -> int:
        return self.numerator // 3 if self.compound else self.numerator

    @property
    def measure(self) -> int:
        return self.numerator * WHOLE // self.denominator

    @property
    def quarter_bpm_factor(self) -> float:
        """Quarter notes per felt beat: 1.5 in 6/8, 0.5 in 3/8, 1 in 4/4."""
        return self.beat_div / DIVISIONS

    @classmethod
    def parse(cls, numerator: int, denominator: int) -> TimeSignature:
        if denominator not in BEAT_UNITS or not 1 <= numerator <= 16 or numerator * WHOLE % denominator:
            return cls()
        return cls(numerator, denominator)


@dataclass
class Grid:
    """Where score positions (in divisions) are in the recording, and how they are snapped."""

    sig: TimeSignature
    div_per_s: float
    origin_s: float  # recording time of score position 0
    pickup: int = 0  # length of the pickup bar in divisions; 0 when bar 1 starts the score
    triplet_beats: frozenset[int] = field(default_factory=frozenset)

    def pos(self, t: float) -> float:
        return (t - self.origin_s) * self.div_per_s

    def step_at(self, x: float) -> int:
        """Grid spacing in the beat holding ``x``: a 16th, or a triplet 8th in a triplet beat."""
        if self.triplet_beats and int(x // self.sig.beat_div) in self.triplet_beats:
            return TRIPLET_STEP
        return STEP

    def snap(self, x: float) -> int:
        step = self.step_at(x)
        return max(0, int(round(x / step)) * step)

    def measure_index(self, pos: int) -> int:
        if self.pickup:
            return 0 if pos < self.pickup else 1 + (pos - self.pickup) // self.sig.measure
        return pos // self.sig.measure

    def measure_start(self, index: int) -> int:
        if self.pickup:
            return 0 if index == 0 else self.pickup + (index - 1) * self.sig.measure
        return index * self.sig.measure

    def measure_len(self, index: int) -> int:
        return self.pickup if self.pickup and index == 0 else self.sig.measure

    def next_barline(self, pos: int) -> int:
        return self.measure_start(self.measure_index(pos) + 1)

    def nearest_barline(self, x: float) -> int:
        i = self.measure_index(max(0, int(x)))
        return min((self.measure_start(i), self.measure_start(i + 1)), key=lambda b: abs(b - x))

    def total_for(self, end: int) -> int:
        """Score length that holds ``end`` and fills the last bar (at least one full bar)."""
        total = self.next_barline(max(end - 1, 0))
        return max(total, self.measure_start(2) if self.pickup else self.sig.measure)

    @property
    def bar_number_offset(self) -> int:
        """Printed number of measure index 0: 0 for a pickup bar, else 1."""
        return 0 if self.pickup else 1


def _grid_phase(starts: list[float]) -> float:
    """Systematic offset of onsets from a grid of unit spacing, in grid units (−0.5…0.5).

    Detected onsets trail the true attack by tens of milliseconds; at 120 BPM that is a third
    of a 16th, enough to tip rounding the wrong way. The circular mean of the onsets' grid
    phase measures that lag so it can be taken out before rounding.
    """
    if len(starts) < 3:
        return 0.0
    angles = np.exp(2j * np.pi * np.asarray(starts))
    mean = angles.mean()
    if abs(mean) < 0.5:  # onsets don't agree on a phase (rubato, wrong tempo): leave them alone
        return 0.0
    return float(np.angle(mean) / (2 * np.pi))


def _onset_lag(starts_beats: list[float]) -> float:
    """Typical offset, in beats, of the onsets that fall close to a beat (None-safe median).

    Onsets near a beat say where the beat really is; the circular mean over the whole 16th grid
    would be pulled about by triplets. Falls back to that mean when few onsets sit on beats.
    """
    near = [x - round(x) for x in starts_beats if abs(x - round(x)) < ON_BEAT_FRAC]
    if len(near) >= 3 and len(near) >= 0.3 * len(starts_beats):
        return float(np.median(near))
    return _grid_phase([4 * x for x in starts_beats]) / 4  # in 16ths of a quarter beat → beats


def _triplet_beats(starts_beats: list[float]) -> frozenset[int]:
    """Beats whose off-beat onsets fit thirds of the beat better than halves and quarters.

    Detected onsets jitter by tens of milliseconds, so one late note must not decide a beat:
    the beat's off-beat onsets are fitted to both grids together, and the closer fit wins.
    At least one onset has to sit close to a third, so straight 8ths never turn into triplets.
    """
    per_beat: dict[int, list[float]] = {}
    for x in starts_beats:
        b = math.floor(x + ON_BEAT_FRAC)  # an onset just before a beat belongs to that beat
        frac = x - b
        if ON_BEAT_FRAC < frac < 1 - ON_BEAT_FRAC:
            per_beat.setdefault(b, []).append(frac)
    out = set()
    for b, fracs in per_beat.items():
        e2 = sum(min(abs(f - g) for g in BINARY) for f in fracs)
        e3 = sum(min(abs(f - g) for g in TERNARY) for f in fracs)
        clear_third = any(min(abs(f - g) for g in TERNARY) < THIRD_TOLERANCE for f in fracs)
        if clear_third and e3 + VOTE_MARGIN < e2:
            out.add(b)
    return frozenset(out)


def make_grid(notes: list[NoteEvent], bpm: float, meter: Meter | None = None,
              time_signature: tuple[int, int] | None = None) -> Grid:
    """The score grid for these notes: time signature, bar 1, pickup, onset lag and triplet beats."""
    bpm = bpm if bpm and bpm > 0 else 120.0
    if meter is not None:
        sig = TimeSignature.parse(meter.numerator, meter.denominator)
    elif time_signature is not None:
        sig = TimeSignature.parse(*time_signature)
    else:
        sig = TimeSignature()
    beat_s = 60.0 / bpm
    div_per_s = sig.beat_div / beat_s
    starts = sorted(n.start_s for n in notes)

    origin, pickup = 0.0, 0
    if meter is not None and starts:
        # Beats of music before the first detected downbeat: whole bars of them move bar 1 back,
        # the rest make a pickup bar. (A note up to a quarter beat early still starts on the beat.)
        before = max(0, math.ceil((meter.first_downbeat_s - starts[0]) / beat_s - 0.25))
        bars_back, pickup_beats = divmod(before, sig.beats_per_bar)
        origin = meter.first_downbeat_s - (bars_back * sig.beats_per_bar + pickup_beats) * beat_s
        pickup = pickup_beats * sig.beat_div

    if starts:
        origin += _onset_lag([(t - origin) / beat_s for t in starts]) * beat_s
    triplets = frozenset()
    if sig.beat_div == DIVISIONS and starts:  # 8th-note triplets in quarter-note beats
        triplets = _triplet_beats([(t - origin) / beat_s for t in starts])
    return Grid(sig, div_per_s, origin, pickup, triplets)


@dataclass
class _Event:
    start: int  # divisions from score start
    length: int
    midi: int | None  # None = rest
    velocity: int = 80


def quantise(notes: list[NoteEvent], grid: Grid, total: int = 0) -> list[_Event]:
    """A single line: notes snapped to the grid, overlaps cut, gaps filled with rests."""
    ordered = sorted(notes, key=lambda n: (n.start_s, -n.midi))
    events: list[_Event] = []
    for n in ordered:
        start = grid.snap(grid.pos(n.start_s))
        end = max(start + grid.step_at(start), grid.snap(grid.pos(n.end_s)))
        if events and start < events[-1].start + events[-1].length:  # overlap → monophonic cut
            prev = events[-1]
            if start <= prev.start:
                continue  # same onset: keep the higher note (sorted first)
            prev.length = start - prev.start
        events.append(_Event(start, end - start, n.midi, n.velocity))
    # A gap of one grid step or less between notes is articulation, not a rest: hold the note through it.
    for prev, nxt in zip(events, events[1:]):
        gap = nxt.start - (prev.start + prev.length)
        if 0 < gap <= TRIPLET_STEP and prev.length >= 2 * STEP:
            prev.length += gap
    if events:  # same at the end of the piece: don't pad the last bar with a lone 16th rest
        last = events[-1]
        end = last.start + last.length
        gap = grid.next_barline(end - 1) - end
        if 0 < gap <= TRIPLET_STEP and last.length >= 2 * STEP:
            last.length += gap
    timeline: list[_Event] = []
    cursor = 0
    for e in events:
        if e.start > cursor:
            timeline.append(_Event(cursor, e.start - cursor, None))
        timeline.append(e)
        cursor = e.start + e.length
    total = max(total, grid.total_for(cursor))
    if total > cursor:
        timeline.append(_Event(cursor, total - cursor, None))
    return timeline


@dataclass
class _Slice:
    start: int
    length: int
    pitches: list[int]  # empty = rest
    from_before: set[int]  # pitches tied in from the previous slice
    into_next: set[int]  # pitches tied on into the next slice
    velocity: int = 70


def chord_slices(notes: list[NoteEvent], grid: Grid, total: int = 0) -> list[_Slice]:
    """Overlapping notes → consecutive slices of sounding pitches, tied where a note continues."""
    raw = [(grid.pos(n.start_s), grid.pos(n.end_s), n.midi, n.velocity) for n in notes]
    # Chord tones are struck together but detected a few ms apart, and released unevenly. Snap
    # every edge within a 16th of a chord change (or a barline) onto it, so the staff shows the
    # chord changes rather than 16th-note slivers between them.
    starts = sorted(grid.snap(a) for a, *_ in raw)
    changes: list[int] = []
    for x in starts:
        if not changes or x - changes[-1] > STEP:
            changes.append(x)

    def snap(x: float) -> int:
        c = nearest(changes, x)
        if c is not None and abs(c - x) <= STEP:
            return c
        bar = grid.nearest_barline(x)
        return bar if abs(bar - x) <= STEP else grid.snap(x)

    def snap_end(x: float, start: int) -> int:
        # A release that rings up to an 8th past the next chord change (or barline) is a tail,
        # not a held note: end it on that change. Only changes after the note's own start count,
        # so a genuinely short note keeps its length.
        i = bisect.bisect_right(changes, x) - 1
        cands = [changes[i]] if i >= 0 else []
        cands.append(grid.measure_start(grid.measure_index(max(0, int(x)))))
        tails = [c for c in cands if c > start and 0 <= x - c <= RELEASE_TAIL_DIV]
        return max(tails) if tails else snap(x)

    spans: list[tuple[int, int, int, int]] = []  # start, end, midi, velocity
    for a_f, b_f, midi, vel in raw:
        a = max(0, snap(a_f))
        b = max(a + grid.step_at(a), snap_end(b_f, a))
        spans.append((a, b, midi, vel))
    end = max((b for _, b, _, _ in spans), default=0)
    total = max(total, grid.total_for(end))
    cuts = sorted({0, total, *(a for a, _, _, _ in spans), *(b for _, b, _, _ in spans)})
    slices: list[_Slice] = []
    starting: dict[int, list[int]] = {}
    ending: dict[int, list[int]] = {}
    for k, (sa, sb, _m, _v) in enumerate(spans):
        starting.setdefault(sa, []).append(k)
        ending.setdefault(sb, []).append(k)
    active: dict[int, tuple[int, int, int, int]] = {}
    for a, b in zip(cuts, cuts[1:]):  # sweep: every span covers whole slices, since its edges are cuts
        for k in ending.get(a, []):
            active.pop(k, None)
        for k in starting.get(a, []):
            active[k] = spans[k]
        sounding = [(m, v, sa, sb) for sa, sb, m, v in active.values()]
        pitches = sorted({m for m, *_ in sounding})
        slices.append(_Slice(a, b - a, pitches,
                             from_before={m for m, _, sa, _ in sounding if sa < a},
                             into_next={m for m, _, _, sb in sounding if sb > b},
                             velocity=max((v for _, v, _, _ in sounding), default=70)))
    return slices


def _split_values(length: int) -> list[tuple[int, str, bool]]:
    out = []
    remaining = length
    while remaining > 0:
        for divs, typ, dotted in NOTE_VALUES:
            if divs <= remaining:
                out.append((divs, typ, dotted))
                remaining -= divs
                break
        else:  # off the grid (cannot happen with snapped input): absorb it rather than loop forever
            break
    return out


@dataclass
class _Piece:
    divs: int
    typ: str
    dotted: bool = False
    triplet: bool = False
    tuplet_start: bool = False
    tuplet_stop: bool = False


def _pieces(a: int, b: int, beat_div: int) -> list[_Piece]:
    """Note values for the segment [a, b): plain values, or triplet values inside one beat."""
    if a % STEP or b % STEP:  # a triplet position: the segment lies inside one triplet beat
        return [_Piece(b - a, TRIPLET_VALUES.get(b - a, "eighth"), triplet=True,
                       tuplet_start=a % beat_div == 0, tuplet_stop=b % beat_div == 0)]
    return [_Piece(d, t, dot) for d, t, dot in _split_values(b - a)]


def _note_xml(midi: int | None, piece: _Piece, flats: bool, tie_start: bool, tie_stop: bool, *,
              chord: bool = False, voice: int | None = None, staff: int | None = None) -> str:
    parts = ["<note>"]
    if chord:
        parts.append("<chord/>")
    if midi is None:
        parts.append("<rest/>")
    else:
        step, alter = (FLAT_SPELL if flats else SHARP_SPELL)[midi % 12]
        octave = midi // 12 - 1
        parts.append(f"<pitch><step>{step}</step>" + (f"<alter>{alter}</alter>" if alter else "")
                     + f"<octave>{octave}</octave></pitch>")
    parts.append(f"<duration>{piece.divs}</duration>")
    if tie_stop:
        parts.append('<tie type="stop"/>')
    if tie_start:
        parts.append('<tie type="start"/>')
    if voice is not None:
        parts.append(f"<voice>{voice}</voice>")
    parts.append(f"<type>{piece.typ}</type>")
    if piece.dotted:
        parts.append("<dot/>")
    if piece.triplet:
        parts.append("<time-modification><actual-notes>3</actual-notes><normal-notes>2</normal-notes>"
                     "</time-modification>")
    if staff is not None:
        parts.append(f"<staff>{staff}</staff>")
    notations = ""
    if midi is not None and (tie_start or tie_stop):
        notations += ('<tied type="stop"/>' if tie_stop else "") + ('<tied type="start"/>' if tie_start else "")
    if not chord and piece.tuplet_start:
        notations += '<tuplet type="start" bracket="yes"/>'
    if not chord and piece.tuplet_stop:
        notations += '<tuplet type="stop"/>'
    if notations:
        parts.append(f"<notations>{notations}</notations>")
    parts.append("</note>")
    return "".join(parts)


def _clef(pitches: list[int]) -> tuple[str, int]:
    pitched = sorted(pitches)
    return ("G", 2) if not pitched or pitched[len(pitched) // 2] >= 57 else ("F", 4)


def _lower_clef(pitches: list[int]) -> tuple[str, int]:
    """The lower staff of a grand staff keeps the bass clef unless three quarters of it is above middle C:
    a bass line under mid-range chords would otherwise hang on ledger lines below a treble clef."""
    pitched = sorted(pitches)
    return ("G", 2) if pitched and pitched[len(pitched) // 4] >= 60 else ("F", 4)


def _cuts(sl: _Slice, grid: Grid) -> list[int]:
    """Where a slice must be cut: at barlines, and around any triplet beat its edges fall in."""
    end = sl.start + sl.length
    cuts = {sl.start, end}
    bar = grid.next_barline(sl.start)
    while bar < end:
        cuts.add(bar)
        bar = grid.next_barline(bar)
    beat = grid.sig.beat_div
    for edge in (sl.start, end):
        if edge % STEP:
            b = edge // beat
            cuts.update(c for c in (b * beat, (b + 1) * beat) if sl.start < c < end)
    return sorted(cuts)


def _write(slices: list[_Slice], flats: bool, measures: dict[int, list[str]], grid: Grid, *,
           voice: int | None = None, staff: int | None = None) -> None:
    """Cut slices at barlines (and around triplet beats), then into note values, tying across every cut."""
    for sl in slices:
        cuts = _cuts(sl, grid)
        segments = list(zip(cuts, cuts[1:]))
        for si, (a, b) in enumerate(segments):
            pieces = _pieces(a, b, grid.sig.beat_div)
            for k, piece in enumerate(pieces):
                is_first = si == 0 and k == 0
                is_last = si == len(segments) - 1 and k == len(pieces) - 1
                for i, midi in enumerate(sl.pitches or [None]):
                    tied = midi is not None
                    measures.setdefault(grid.measure_index(a), []).append(_note_xml(
                        midi, piece, flats,
                        tie_start=tied and (not is_last or midi in sl.into_next),
                        tie_stop=tied and (not is_first or midi in sl.from_before),
                        chord=i > 0, voice=voice, staff=staff,
                    ))


def split_voices(notes: list[NoteEvent]) -> tuple[list[NoteEvent], list[NoteEvent]]:
    """Melody and accompaniment. Notes already labelled keep their voice; overlapping "melody"
    notes (a polyphonic MIDI file, hand-made chords) are split by the skyline rule: a note held
    mostly under a higher one is accompaniment."""
    marked = [n for n in notes if n.voice == "melody"]
    melody, accompaniment = [], [n for n in notes if n.voice == "accompaniment"]
    index = NoteIndex(marked)
    for n in marked:
        dur = max(n.end_s - n.start_s, 1e-6)
        under = sum(max(0.0, min(n.end_s, o.end_s) - max(n.start_s, o.start_s))
                    for o in index.overlapping(n.start_s, n.end_s) if o.midi > n.midi)
        (accompaniment if under >= 0.5 * dur else melody).append(n)
    return melody, accompaniment


def _tempo_xml(sig: TimeSignature, bpm: float) -> str:
    unit = "quarter" if sig.compound else BEAT_UNITS[sig.denominator]
    dot = "<beat-unit-dot/>" if sig.compound else ""
    return ('<direction placement="above"><direction-type><metronome>'
            f"<beat-unit>{unit}</beat-unit>{dot}<per-minute>{round(bpm)}</per-minute></metronome></direction-type>"
            f'<sound tempo="{round(bpm * sig.quarter_bpm_factor, 2)}"/></direction>')


def notes_to_musicxml(notes: list[NoteEvent], *, bpm: float = 120.0, title: str = "Free-Wave",
                      key_tonic: str | None = None, key_mode: str | None = None, meter: Meter | None = None,
                      time_signature: tuple[int, int] | None = None) -> str:
    """``bpm`` counts the beats of the time signature: quarters in 4/4, dotted quarters in 6/8."""
    bpm = bpm if bpm and bpm > 0 else 120.0
    fifths = key_fifths(key_tonic, key_mode)
    flats = fifths < 0
    melody, accompaniment = split_voices(notes)
    # One grid for both staves, so they stay aligned; the melody says where the beat is.
    grid = make_grid(melody or accompaniment, bpm, meter, time_signature)
    end = int(math.ceil(max((grid.pos(n.end_s) for n in notes), default=0.0)))
    total = grid.total_for(max(end, 1))

    # Snapping can push the last note past the estimated end: lay both staves out again on the
    # longer length, so they end on the same barline.
    events = quantise(melody, grid, total)
    under = chord_slices(accompaniment, grid, total) if accompaniment else []
    longest = max([total] + [e.start + e.length for e in events] + [s.start + s.length for s in under])
    if longest > total:
        total = longest
        events = quantise(melody, grid, total)
        under = chord_slices(accompaniment, grid, total) if accompaniment else []
    lead = [_Slice(e.start, e.length, [e.midi] if e.midi is not None else [], set(), set(), e.velocity)
            for e in events]
    measures: dict[int, list[str]] = {}
    if not accompaniment:
        _write(lead, flats, measures, grid)
        staves = ""
        clefs = "<clef><sign>{}</sign><line>{}</line></clef>".format(*_clef([n.midi for n in melody]))
        part_name = "Melody"
    else:
        lower: dict[int, list[str]] = {}
        _write(lead, flats, measures, grid, voice=1, staff=1)
        _write(under, flats, lower, grid, voice=5, staff=2)
        for m in set(measures) | set(lower):
            measures.setdefault(m, []).extend(
                [f"<backup><duration>{grid.measure_len(m)}</duration></backup>", *lower.get(m, [])])
        staves = "<staves>2</staves>"
        upper_clef = _clef([n.midi for n in melody]) if melody else ("G", 2)
        clefs = ('<clef number="1"><sign>{}</sign><line>{}</line></clef>'.format(*upper_clef)
                 + '<clef number="2"><sign>{}</sign><line>{}</line></clef>'.format(*_lower_clef([n.midi for n in accompaniment])))
        part_name = "Melody and accompaniment"

    sig = grid.sig
    body = []
    for m in range(len(measures)):
        attrs = ""
        if m == 0:
            attrs = (
                f"<attributes><divisions>{DIVISIONS}</divisions><key><fifths>{fifths}</fifths></key>"
                f"<time><beats>{sig.numerator}</beats><beat-type>{sig.denominator}</beat-type></time>"
                f"{staves}{clefs}</attributes>{_tempo_xml(sig, bpm)}"
            )
        number = m + grid.bar_number_offset
        implicit = ' implicit="yes"' if grid.pickup and m == 0 else ""
        body.append(f'<measure number="{number}"{implicit}>{attrs}{"".join(measures.get(m, []))}</measure>')

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" '
        '"http://www.musicxml.org/dtds/partwise.dtd">\n'
        '<score-partwise version="4.0">'
        f"<work><work-title>{escape(title)}</work-title></work>"
        "<identification><encoding><software>Free-Wave</software></encoding></identification>"
        f'<part-list><score-part id="P1"><part-name>{part_name}</part-name></score-part></part-list>'
        f'<part id="P1">{"".join(body)}</part></score-partwise>\n'
    )

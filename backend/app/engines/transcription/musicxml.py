"""Note events → MusicXML 4.0 (score-partwise), for display (OSMD) and download.

Notes are quantised to a 16th-note grid at the given tempo, in 4/4. Durations that do not
fit one note value, or that cross a barline, become tied notes.

* The **melody** is one line on the upper staff: when its notes overlap, the earlier note is
  cut at the next onset.
* The **accompaniment**, when there is one, goes on a second staff as chords: the timeline is
  cut wherever a note starts or ends, each slice holds the pitches sounding in it, and a
  pitch held across a cut is tied.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass
from xml.sax.saxutils import escape

import numpy as np

from app.engines.transcription.timeline import NoteIndex, nearest
from app.schemas.usr import NoteEvent

DIVISIONS = 4  # per quarter note → 1 division = one 16th
MEASURE = 16  # 4/4
RELEASE_TAIL_DIV = 2  # an 8th: accompaniment releases ring on about this long
NOTE_VALUES = [  # (divisions, type, dotted)
    (16, "whole", False), (12, "half", True), (8, "half", False), (6, "quarter", True),
    (4, "quarter", False), (3, "eighth", True), (2, "eighth", False), (1, "16th", False),
]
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


@dataclass
class _Event:
    start: int  # divisions from score start
    length: int
    midi: int | None  # None = rest
    velocity: int = 80


def _grid_phase(starts_div: list[float]) -> float:
    """Systematic offset of onsets from the 16th grid, in divisions (−0.5…0.5).

    Detected onsets trail the true attack by tens of milliseconds; at 120 BPM that is a third
    of a 16th, enough to tip rounding the wrong way. The circular mean of the onsets' grid
    phase measures that lag so it can be taken out before rounding.
    """
    if len(starts_div) < 3:
        return 0.0
    angles = np.exp(2j * np.pi * np.asarray(starts_div))
    mean = angles.mean()
    if abs(mean) < 0.5:  # onsets don't agree on a phase (rubato, wrong tempo): leave them alone
        return 0.0
    return float(np.angle(mean) / (2 * np.pi))


def quantise(notes: list[NoteEvent], bpm: float, phase: float | None = None, total: int = 0) -> list[_Event]:
    div_per_s = bpm / 60.0 * DIVISIONS
    ordered = sorted(notes, key=lambda n: (n.start_s, -n.midi))
    if phase is None:
        phase = _grid_phase([n.start_s * div_per_s for n in ordered])
    events: list[_Event] = []
    for n in ordered:
        start = max(0, int(round(n.start_s * div_per_s - phase)))
        end = max(start + 1, int(round(n.end_s * div_per_s - phase)))
        if events and start < events[-1].start + events[-1].length:  # overlap → monophonic cut
            prev = events[-1]
            if start <= prev.start:
                continue  # same onset: keep the higher note (sorted first)
            prev.length = start - prev.start
        events.append(_Event(start, end - start, n.midi, n.velocity))
    # A gap of one 16th or less between notes is articulation, not a rest: hold the note through it.
    for prev, nxt in zip(events, events[1:]):
        gap = nxt.start - (prev.start + prev.length)
        if 0 < gap <= 1 and prev.length >= 2:
            prev.length += gap
    if events:  # same at the end of the piece: don't pad the last bar with a lone 16th rest
        last = events[-1]
        gap = -(last.start + last.length) % MEASURE
        if 0 < gap <= 1 and last.length >= 2:
            last.length += gap
    # Insert rests in the gaps and pad the final measure.
    timeline: list[_Event] = []
    cursor = 0
    for e in events:
        if e.start > cursor:
            timeline.append(_Event(cursor, e.start - cursor, None))
        timeline.append(e)
        cursor = e.start + e.length
    total = max(total, MEASURE, -(-cursor // MEASURE) * MEASURE)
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


def chord_slices(notes: list[NoteEvent], bpm: float, phase: float, total: int = 0) -> list[_Slice]:
    """Overlapping notes → consecutive slices of sounding pitches, tied where a note continues."""
    div_per_s = bpm / 60.0 * DIVISIONS
    raw = [(n.start_s * div_per_s - phase, n.end_s * div_per_s - phase, n.midi, n.velocity) for n in notes]
    # Chord tones are struck together but detected a few ms apart, and released unevenly. Snap
    # every edge within a 16th of a chord change (or a barline) onto it, so the staff shows the
    # chord changes rather than 16th-note slivers between them.
    starts = sorted(round(a) for a, *_ in raw)
    changes: list[int] = []
    for x in starts:
        if not changes or x - changes[-1] > 1:
            changes.append(x)

    def snap(x: float) -> int:
        c = nearest(changes, x)
        if c is not None and abs(c - x) <= 1:
            return c
        bar = round(x / MEASURE) * MEASURE
        return bar if abs(bar - x) <= 1 else int(round(x))

    def snap_end(x: float, start: int) -> int:
        # A release that rings up to an 8th past the next chord change (or barline) is a tail,
        # not a held note: end it on that change. Only changes after the note's own start count,
        # so a genuinely short note keeps its length.
        i = bisect.bisect_right(changes, x) - 1
        cands = [changes[i]] if i >= 0 else []
        cands.append(int(x // MEASURE) * MEASURE)
        tails = [c for c in cands if c > start and 0 <= x - c <= RELEASE_TAIL_DIV]
        return max(tails) if tails else snap(x)

    spans: list[tuple[int, int, int, int]] = []  # start, end, midi, velocity
    for a_f, b_f, midi, vel in raw:
        a = max(0, snap(a_f))
        b = max(a + 1, snap_end(b_f, a))
        spans.append((a, b, midi, vel))
    end = max((b for _, b, _, _ in spans), default=0)
    total = max(total, MEASURE, -(-end // MEASURE) * MEASURE)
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
    return out


def _note_xml(midi: int | None, divs: int, typ: str, dotted: bool, flats: bool,
              tie_start: bool, tie_stop: bool, velocity: int, *, chord: bool = False,
              voice: int | None = None, staff: int | None = None) -> str:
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
    parts.append(f"<duration>{divs}</duration>")
    if tie_stop:
        parts.append('<tie type="stop"/>')
    if tie_start:
        parts.append('<tie type="start"/>')
    if voice is not None:
        parts.append(f"<voice>{voice}</voice>")
    parts.append(f"<type>{typ}</type>")
    if dotted:
        parts.append("<dot/>")
    if staff is not None:
        parts.append(f"<staff>{staff}</staff>")
    if midi is not None and (tie_start or tie_stop):
        ties = ('<tied type="stop"/>' if tie_stop else "") + ('<tied type="start"/>' if tie_start else "")
        parts.append(f"<notations>{ties}</notations>")
    parts.append("</note>")
    return "".join(parts)


def _clef(pitches: list[int]) -> tuple[str, int]:
    pitched = sorted(pitches)
    return ("G", 2) if not pitched or pitched[len(pitched) // 2] >= 57 else ("F", 4)


def _write(slices: list[_Slice], flats: bool, measures: dict[int, list[str]], *, voice: int | None = None,
           staff: int | None = None) -> None:
    """Cut slices at barlines, then into representable note values, tying across every cut."""
    for sl in slices:
        pos, remaining = sl.start, sl.length
        while remaining > 0:
            m = pos // MEASURE
            chunk = min(MEASURE - pos % MEASURE, remaining)
            pieces = _split_values(chunk)
            for k, (divs, typ, dotted) in enumerate(pieces):
                is_first = pos == sl.start and k == 0
                is_last = chunk == remaining and k == len(pieces) - 1
                for i, midi in enumerate(sl.pitches or [None]):
                    tied = midi is not None
                    measures.setdefault(m, []).append(_note_xml(
                        midi, divs, typ, dotted, flats,
                        tie_start=tied and (not is_last or midi in sl.into_next),
                        tie_stop=tied and (not is_first or midi in sl.from_before),
                        velocity=sl.velocity, chord=i > 0, voice=voice, staff=staff,
                    ))
            pos += chunk
            remaining -= chunk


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


def notes_to_musicxml(notes: list[NoteEvent], *, bpm: float = 120.0, title: str = "Free-Wave",
                      key_tonic: str | None = None, key_mode: str | None = None) -> str:
    bpm = bpm if bpm and bpm > 0 else 120.0
    fifths = key_fifths(key_tonic, key_mode)
    flats = fifths < 0
    melody, accompaniment = split_voices(notes)
    div_per_s = bpm / 60.0 * DIVISIONS
    # One grid phase for both staves, so they stay aligned.
    phase = _grid_phase(sorted(n.start_s * div_per_s for n in (melody or accompaniment)))
    end = max((n.end_s for n in notes), default=0.0) * div_per_s - phase
    total = max(MEASURE, -(-int(round(end)) // MEASURE) * MEASURE)

    lead = [_Slice(e.start, e.length, [e.midi] if e.midi is not None else [], set(), set(), e.velocity)
            for e in quantise(melody, bpm, phase, total)]
    measures: dict[int, list[str]] = {}
    if not accompaniment:
        _write(lead, flats, measures)
        staves = ""
        clefs = "<clef><sign>{}</sign><line>{}</line></clef>".format(*_clef([n.midi for n in melody]))
        part_name = "Melody"
    else:
        lower: dict[int, list[str]] = {}
        _write(lead, flats, measures, voice=1, staff=1)
        _write(chord_slices(accompaniment, bpm, phase, total), flats, lower, voice=5, staff=2)
        for m in set(measures) | set(lower):
            measures.setdefault(m, []).extend([f"<backup><duration>{MEASURE}</duration></backup>", *lower.get(m, [])])
        staves = "<staves>2</staves>"
        upper_clef = _clef([n.midi for n in melody]) if melody else ("G", 2)
        clefs = ('<clef number="1"><sign>{}</sign><line>{}</line></clef>'.format(*upper_clef)
                 + '<clef number="2"><sign>{}</sign><line>{}</line></clef>'.format(*_clef([n.midi for n in accompaniment])))
        part_name = "Melody and accompaniment"

    body = []
    for m in range(len(measures)):
        attrs = ""
        if m == 0:
            attrs = (
                f"<attributes><divisions>{DIVISIONS}</divisions><key><fifths>{fifths}</fifths></key>"
                f"<time><beats>4</beats><beat-type>4</beat-type></time>{staves}{clefs}</attributes>"
                '<direction placement="above"><direction-type><metronome><beat-unit>quarter</beat-unit>'
                f"<per-minute>{round(bpm)}</per-minute></metronome></direction-type>"
                f'<sound tempo="{round(bpm, 2)}"/></direction>'
            )
        body.append(f'<measure number="{m + 1}">{attrs}{"".join(measures.get(m, []))}</measure>')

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

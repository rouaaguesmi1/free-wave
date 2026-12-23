"""MIDI export/import (Standard MIDI File, type 1) via mido."""

from __future__ import annotations

import io

import mido

from app.engines.pitch.notes import midi_to_frequency, midi_to_name
from app.engines.transcription.musicxml import TimeSignature
from app.schemas.usr import NoteEvent

TICKS_PER_BEAT = 480


def notes_to_midi(notes: list[NoteEvent], *, bpm: float = 120.0, program: int = 0,
                  track_name: str = "Free-Wave", time_signature: tuple[int, int] = (4, 4)) -> bytes:
    """Encode note events (seconds) as a 2-track SMF: tempo map + notes on channel 0.

    ``bpm`` counts the beats of the time signature (dotted quarters in 6/8); MIDI's tempo is per
    quarter note, so it is converted. Notes keep their times in the recording, so the file lines
    up with the audio in a DAW; bar lines follow the MIDI convention of starting at time 0.
    """
    bpm = bpm if bpm and bpm > 0 else 120.0
    sig = TimeSignature.parse(*time_signature)
    quarter_bpm = bpm * sig.quarter_bpm_factor
    ticks_per_s = TICKS_PER_BEAT * quarter_bpm / 60.0

    mid = mido.MidiFile(type=1, ticks_per_beat=TICKS_PER_BEAT)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(quarter_bpm), time=0))
    meta.append(mido.MetaMessage("time_signature", numerator=sig.numerator, denominator=sig.denominator,
                                 clocks_per_click=36 if sig.compound else 24, time=0))
    meta.append(mido.MetaMessage("end_of_track", time=0))
    mid.tracks.append(meta)

    track = mido.MidiTrack()
    track.append(mido.MetaMessage("track_name", name=track_name, time=0))
    track.append(mido.Message("program_change", program=max(0, min(127, program)), channel=0, time=0))

    events: list[tuple[int, int, mido.Message]] = []  # (tick, order, msg); note_off (0) sorts first
    for n in notes:
        on = int(round(n.start_s * ticks_per_s))
        off = max(on + 1, int(round(n.end_s * ticks_per_s)))
        events.append((on, 1, mido.Message("note_on", note=n.midi, velocity=n.velocity, channel=0)))
        events.append((off, 0, mido.Message("note_off", note=n.midi, velocity=0, channel=0)))
    events.sort(key=lambda e: (e[0], e[1]))

    last = 0
    for tick, _, msg in events:
        track.append(msg.copy(time=tick - last))
        last = tick
    track.append(mido.MetaMessage("end_of_track", time=0))
    mid.tracks.append(track)

    buf = io.BytesIO()
    mid.save(file=buf)
    return buf.getvalue()


def midi_to_notes(data: bytes, a4_hz: float = 440.0) -> tuple[list[NoteEvent], float]:
    """Decode an SMF into note events (seconds, tempo map applied). Returns (notes, first bpm)."""
    mid = mido.MidiFile(file=io.BytesIO(data))
    bpm = 120.0
    for track in mid.tracks:
        tempo_msg = next((m for m in track if m.type == "set_tempo"), None)
        if tempo_msg:
            bpm = round(mido.tempo2bpm(tempo_msg.tempo), 3)
            break

    t = 0.0
    active: dict[tuple[int, int], list[tuple[float, int]]] = {}
    notes: list[NoteEvent] = []
    for msg in mid:  # iterating a MidiFile yields messages with `time` in seconds, merged across tracks
        t += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            active.setdefault((msg.channel, msg.note), []).append((t, msg.velocity))
        elif msg.type in ("note_off", "note_on"):
            stack = active.get((msg.channel, msg.note))
            if stack:
                start, vel = stack.pop(0)
                if t > start:
                    notes.append(NoteEvent(
                        start_s=round(start, 4), end_s=round(t, 4), midi=msg.note, name=midi_to_name(msg.note),
                        frequency_hz=round(midi_to_frequency(msg.note, a4_hz), 3), velocity=max(1, vel),
                        confidence=1.0,
                    ))
    notes.sort(key=lambda n: (n.start_s, n.midi))
    return notes, bpm


def midi_time_signature(data: bytes) -> tuple[int, int] | None:
    """The first time signature in an SMF, if it has one."""
    mid = mido.MidiFile(file=io.BytesIO(data))
    for track in mid.tracks:
        for msg in track:
            if msg.type == "time_signature":
                return msg.numerator, msg.denominator
    return None

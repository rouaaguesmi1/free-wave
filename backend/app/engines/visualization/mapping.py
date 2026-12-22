"""Audio features → visual parameters (USR.visual_parameters).

The mapping is deterministic and documented, so the same recording always produces the
same visual world:

* hue        ← key tonic on the circle of fifths (30° per fifth); minor keys shift +180°
* saturation ← energy · lightness ← brightness
* turbulence ← tension and rhythmic density · pulse ← tempo
* geometry   ← dominant character (percussive → lattice, tense → spiral, calm → sphere, else torus)
"""

from __future__ import annotations

import colorsys

from app.schemas.usr import USR, VisualParameters

_PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
       "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def _hex(h: float, s: float, light: float) -> str:
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, max(0, min(1, light)), max(0, min(1, s)))
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def visual_parameters(usr: USR) -> VisualParameters:
    mf, em = usr.musical_features, usr.emotional_features
    dims = em.dimensions if em else {}
    energy = float(dims.get("energy", 0.5))
    brightness = float(dims.get("brightness", 0.5))
    tension = float(dims.get("tension", 0.3))
    calm = float(dims.get("calmness", 0.5))
    intensity = float(dims.get("intensity", 0.5))

    hue = 210.0
    if mf.key and mf.key.tonic in _PC:
        fifths_pos = (_PC[mf.key.tonic] * 7) % 12  # position on the circle of fifths
        hue = (fifths_pos * 30.0 + (180.0 if mf.key.mode == "minor" else 0.0)) % 360

    sat = 0.45 + 0.5 * energy
    light = 0.35 + 0.3 * brightness
    palette = [_hex(hue + off, sat, light + dl) for off, dl in ((0, 0), (30, 0.08), (-30, -0.05), (150, 0.1), (180, -0.1))]

    percussive = usr.timbre.percussive_ratio if usr.timbre else 0.0
    if percussive > 0.55:
        geometry = "lattice"
    elif tension > 0.55:
        geometry = "spiral"
    elif calm > 0.6:
        geometry = "sphere"
    else:
        geometry = "torus"

    return VisualParameters(
        palette=palette, base_hue=round(hue, 2), energy=round(energy, 3), brightness=round(brightness, 3),
        turbulence=round(min(1.0, 0.6 * tension + 0.4 * intensity), 3),
        pulse_bpm=round(mf.tempo.bpm if mf.tempo else 90.0, 2),
        particle_count=int(800 + 3200 * energy), geometry=geometry,  # type: ignore[arg-type]
    )

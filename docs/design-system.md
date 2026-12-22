# Free-Wave design system

The product is a measuring instrument for sound, so the interface borrows from the things people have used
to look at sound for a century: oscilloscopes, spectrum analysers, and acoustics textbooks. That source
drives every rule below. When a choice is not covered here, ask what a well-made lab instrument would do.

**The one memorable thing:** the live trace. Each lab opens on its display (a scope with a graticule),
and the dashboard opens on a trace you can play with your pointer. Everything else stays quiet.

## Colour

| Token | Hex | Role |
|-------|-----|------|
| `ink` | `#121729` | Page background: night-indigo, not neutral black |
| `screen` | `#0e1322` | Inside a scope display: one step darker than the page |
| `panel` | `#1b2238` | Control strips, raised surfaces |
| `grid` | `#2c3552` | Graticule lines, hairline separators, default borders |
| `grid-strong` | `#3d4870` | Hovered borders, major graticule divisions |
| `porcelain` | `#e9e4d6` | Primary text |
| `muted` | `#9aa3bd` | Secondary text (5.6:1 on ink) |
| `faint` | `#6b7493` | Axis ticks and disabled text; never for body copy |
| `phosphor` | `#f4b860` | Primary trace, the selected/active state, primary action |
| `glass` | `#6fd3e0` | Second trace, playhead, focus ring |

**Semantic colours:** `signal-green #8fd694` (success, harmonic stem), `signal-red #ef7a6b` (errors, destructive
actions, percussive stem). Confidence uses opacity of the porcelain text, not a traffic light, because a
low-confidence estimate is not an error.

**Data colour:** spectrograms use the perceptually uniform *inferno* ramp. Waveforms are phosphor, and
comparison traces are glass. Multiple traces cycle phosphor → glass → green → red → porcelain.

**Gradients:** none as decoration. The only gradients are data (the spectrogram ramp) and the mood map's
valence/arousal axes, where colour encodes position.

## Typography

- **Instrument Serif, italic**: display only (page titles and the dashboard headline). Sizes 36 / 60 / 72 px.
- **Instrument Sans (variable)**: everything else. 400 for text, 500 for labels and values, 600 for buttons.
- Measurements use `font-variant-numeric: tabular-nums` (`.tabular`), not a monospace face.
- Scale (after *The Elements of Typographic Style*): 12 · 14 · 16 · 21 · 36 · 60 · 72 px.
  Captions/axes 12, UI 14, body 16 (line-height 1.55), lead 21 (1.4), display 36–72 (1.02).
- Sentence case everywhere. No all-caps labels, no letter-spaced eyebrows, and no single accented words in headlines.
- Measure ≤ 70 characters for prose (`max-w-prose` / `max-w-[62ch]`).

## Spacing & layout

- 4 px base: 4 · 8 · 12 · 16 · 24 · 32 · 48 · 64 · 96.
- Shell: a left **rack** (240 px) listing the labs, and the content column next to it. Below `lg` (1024 px) the
  rack becomes a horizontally scrolling strip at the top.
- Each lab page follows the same reading order: **title + one-line purpose → the display → its controls →
  derived readings**. The display always spans the full content width. Controls and readings sit in an
  asymmetric 8/4 or 7/5 grid, never in a grid of identical cards.
- Text is left-aligned. Numbers are right-aligned in tables and readouts.

## Shape & elevation

- Radius follows hierarchy: displays `14px`, controls and panels `8px`, chips and toggles `999px`.
  Plain text sections have no container at all.
- **No drop shadows.** Depth is expressed by surface colour (ink → panel → screen) and 1 px `grid` borders.
- No glassmorphism, blur or glow.

## Components & states

| State | Treatment |
|-------|-----------|
| Default | `grid` border, `panel` or transparent fill |
| Hover | border → `grid-strong`, text → porcelain |
| Active / selected | phosphor text or phosphor 1 px border; the rack shows a phosphor tick |
| Selected data item | a porcelain 2 px outline around the mark (e.g. a note in the piano roll), because phosphor is already the mark's own colour |
| Focus | 2 px `glass` outline, 2 px offset, always visible with the keyboard |
| Disabled | `faint` text, `cursor-not-allowed`, no hover change |
| Busy | the button keeps its width and says what it is doing ("Analysing…") |
| Error | `signal-red` text that says what failed and what to do next |
| Empty | one sentence of direction plus the action that fills it |

## Motion

- Motion is reserved for **data** (traces, playheads, particles) and for answers to user actions.
- No entrance animations, no hover lifts, no parallax.
- Transitions: 120 ms on colour/border only.
- `prefers-reduced-motion`: the 3D universe and the hero trace freeze to a still frame, and playheads still move
  (they carry information).

## Breakpoints

Tailwind defaults: `sm 640`, `md 768`, `lg 1024`, `xl 1280`. Displays keep a minimum height of 180 px on
mobile. Control grids collapse to one column below `md`.

## Copy

Name things by what users do: "Upload a recording", "Analyse", "Export MIDI". Estimates say they are estimates
and show a confidence. Errors state the cause and the fix. Empty states invite the next action.

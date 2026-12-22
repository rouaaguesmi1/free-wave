/** Perceptually uniform "inferno" ramp (matplotlib), 9 anchors interpolated to a 256-entry LUT. */
const ANCHORS: [number, number, number][] = [
  [0, 0, 4], [31, 12, 72], [85, 15, 109], [136, 34, 106], [186, 54, 85], [227, 89, 51], [249, 140, 10],
  [249, 201, 50], [252, 255, 164],
];

export const INFERNO: Uint8ClampedArray = (() => {
  const lut = new Uint8ClampedArray(256 * 3);
  for (let i = 0; i < 256; i++) {
    const x = (i / 255) * (ANCHORS.length - 1);
    const a = Math.floor(x);
    const b = Math.min(a + 1, ANCHORS.length - 1);
    const t = x - a;
    for (let c = 0; c < 3; c++) lut[i * 3 + c] = ANCHORS[a][c] + (ANCHORS[b][c] - ANCHORS[a][c]) * t;
  }
  return lut;
})();

/** Trace colours in fixed order (design-system.md: phosphor → glass → green → red → porcelain). */
export const TRACE_COLORS = ["#f4b860", "#6fd3e0", "#8fd694", "#ef7a6b", "#e9e4d6", "#b9a6f0"];

export const THEME = {
  ink: "#121729",
  screen: "#0e1322",
  panel: "#1b2238",
  grid: "#2c3552",
  gridStrong: "#3d4870",
  porcelain: "#e9e4d6",
  muted: "#9aa3bd",
  faint: "#6b7493",
  phosphor: "#f4b860",
  glass: "#6fd3e0",
  green: "#8fd694",
  red: "#ef7a6b",
};

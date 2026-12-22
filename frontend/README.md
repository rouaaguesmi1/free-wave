# Free-Wave frontend

Next.js 16 (App Router) + React 19 + Tailwind 4. Talks to the FastAPI engine in `../backend`.

```bash
npm install
cp .env.example .env.local   # NEXT_PUBLIC_API_URL, default http://localhost:8000
npm run dev                  # http://localhost:3000
```

| Script | What it does |
|---|---|
| `npm run dev` | Development server |
| `npm run build` / `npm start` | Production build and server |
| `npm test` | Unit tests (vitest) |
| `npm run typecheck` | `tsc --noEmit` |
| `npm run lint` | ESLint (Next + React Compiler rules) |
| `npm run types` | Regenerate `lib/usr.d.ts` from `../shared/schemas/usr.schema.json` |

Layout:

- `app/<lab>/` — one route per lab; each page is a server shell around a client component.
- `components/interface/` — rack navigation, buttons, readouts, the lab frame.
- `components/visualizations/` — canvas scopes (waveform, spectrum, spectrogram, hero trace) and the 3D universe.
- `components/music/`, `components/audio/` — piano roll, sheet music, intake, transport, stem mixer.
- `hooks/` — selected recording, USR loading, audio player.
- `lib/` — API client, note maths, Web Audio synth, formatting, generated USR types.

Visual rules live in [`../docs/design-system.md`](../docs/design-system.md).

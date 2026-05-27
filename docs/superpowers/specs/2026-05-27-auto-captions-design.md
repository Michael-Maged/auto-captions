# Auto Captions — Design Spec

**Date:** 2026-05-27
**Status:** Approved (brainstorming complete, ready for implementation planning)

## 1. Summary

A local-first web application that takes a user-uploaded video, automatically
transcribes the speech, lets the user edit the transcript and fully customize
caption styling in an interactive editor, then renders a new video with the
captions burned in. Optimized for short-to-long-form vertical video content
(TikTok/Reels/Shorts/YouTube) in multiple languages, with first-class support
for English and Arabic (including dialectal/accented speech).

**Target user (v1):** the developer (Michael) running the app on his own Windows
machine with an NVIDIA GPU. Anonymous, single-user, local-only. Designed so user
accounts and public deployment can be added in v2 without schema rewrites.

**Hard constraints:**
- **$0/month** to operate (no paid APIs, no cloud bills for v1)
- **Fast** transcription (uses local GPU — Whisper `large-v3` in ~3–8 min per
  hour of video)
- **Multilingual** with strong English and Arabic support, including accents
- **Long-form** capable (up to 1 hour+ video)
- **Full styling control** in the editor (font, color, stroke, shadow,
  position, animations, per-word highlight)
- **Editable transcript** before render

## 2. Architecture

Local-first; runs entirely on the developer's machine via `docker compose up`.
The app opens in the browser at `http://localhost:5173`. Same shape is
deployable to a VPS later without code changes (env vars + volumes only).

### 2.1 Services

```
┌─────────────┐   HTTP    ┌──────────────┐
│  Frontend   │ ────────► │   Backend    │
│ React/Vite  │           │   FastAPI    │
│   :5173     │ ◄──────── │    :8000     │
└─────────────┘    WS      └──────┬───────┘
                                  │ enqueue jobs
                                  ▼
                          ┌──────────────┐
                          │    Redis     │ ◄── ARQ Worker
                          │    :6379     │     (faster-whisper + ffmpeg
                          └──────────────┘      + libass, GPU passthrough)
                                  ▲
                                  │
                          ┌──────────────┐
                          │   Postgres   │
                          │    :5432     │
                          └──────────────┘

Local disk: ./data/projects/{project_id}/   (source.mp4, audio.wav, output.mp4)
```

Four containers in one `docker-compose.yml`:

1. **postgres** — project metadata, transcripts (JSONB), styles (JSONB), jobs
2. **redis** — ARQ job queue + pub/sub for progress updates → WS
3. **backend** — FastAPI (HTTP + WebSocket). Stateless. Never runs heavy work.
4. **worker** — ARQ process. Loads faster-whisper model once at startup,
   consumes transcribe + render jobs. Built on a CUDA base image with ffmpeg,
   libass, and bundled fonts.

### 2.2 Stack

**Backend**
- Python 3.11
- FastAPI (HTTP + WebSocket)
- SQLAlchemy 2.0 (async) + asyncpg
- Pydantic v2 + pydantic-settings
- ARQ (Redis-backed async job queue)
- faster-whisper (CTranslate2, CUDA, float16)
- ffmpeg-python (subprocess wrapper) — uses system ffmpeg + libass

**Frontend**
- React 18 + Vite + TypeScript
- Zustand (state)
- Tailwind CSS (styling)
- libass-wasm (live caption preview that matches backend renderer exactly)
- wavesurfer.js (timeline waveform)

**Rendering**
- ASS subtitle format generated from `{transcript, style}`
- ffmpeg with `ass=...` libass filter for burn-in
- Bundled fonts: Cairo, Noto Sans Arabic, Inter, Anton, Noto Color Emoji

### 2.3 Why these choices

- **ARQ over Celery**: async-native, far less config, perfect for an
  ffmpeg-heavy + API-call-heavy worker. Same recovery semantics.
- **libass + ASS** for rendering: native RTL (Arabic), built-in karaoke
  timing (`\k`, `\kf`), full styling tags (stroke, shadow, fade, scale,
  rotation). Switching styles = re-render same ASS rules; no engine changes.
- **libass-wasm in the browser** for live preview: parses the same `.ass`
  rules the backend would burn. WYSIWYG with zero drift risk on style.
- **faster-whisper `large-v3`**: best free option for accented English and
  Arabic. CTranslate2 makes it ~4× faster than openai-whisper at equal
  quality. Local GPU = $0 to run.

## 3. Data model

### 3.1 Postgres tables

```
projects
  id              uuid PK
  created_at      timestamptz
  updated_at      timestamptz
  source_filename text
  duration_sec    float        nullable
  language        text         nullable    -- detected or user-set
  status          text         -- uploaded | transcribing | ready
                               -- | rendering | done | failed
  style           jsonb        -- caption styling
  transcript      jsonb        -- nullable until transcription done
  expires_at      timestamptz  -- TTL: 48h after creation (anonymous cleanup)

jobs
  id              uuid PK
  project_id      uuid FK
  kind            text         -- transcribe | render
  status          text         -- queued | running | done | failed
  progress        float        -- 0.0–1.0
  message         text         -- current step
  error           text         nullable
  result_path     text         nullable
  created_at      timestamptz
  finished_at     timestamptz  nullable
```

**Forward-compat for accounts (v2):** add `user_id` column to `projects`,
drop `expires_at` for logged-in users. No other schema changes needed.

### 3.2 Transcript JSON (word-level)

```json
{
  "language": "ar",
  "segments": [
    {
      "start": 0.0, "end": 3.2,
      "text": "مرحبا بكم في الفيديو",
      "words": [
        {"w": "مرحبا", "start": 0.0, "end": 0.6, "conf": 0.97},
        {"w": "بكم",   "start": 0.6, "end": 0.9, "conf": 0.95}
      ]
    }
  ]
}
```

Word-level timestamps are the foundation: they drive playhead-sync
highlighting in the editor, retiming in the timeline, and per-word
animation in the renderer.

### 3.3 Style JSON

```json
{
  "font_family": "Cairo",
  "font_size": 64,
  "font_weight": 700,
  "primary_color": "#FFFFFF",
  "highlight_color": "#FFD400",
  "stroke_color": "#000000",
  "stroke_width": 4,
  "shadow": {"x": 2, "y": 2, "blur": 4, "color": "#000000AA"},
  "position": {"anchor": "bottom-center", "margin_v": 120, "margin_h": 60},
  "animation": "word_highlight",
  "max_words_per_line": 4,
  "max_lines": 2,
  "uppercase": false,
  "rtl_auto": true
}
```

`animation` values: `none` | `word_highlight` | `karaoke` | `pop_in`.

### 3.4 Storage layout

```
./data/projects/{project_id}/
  source.mp4         # original upload
  audio.wav          # extracted 16kHz mono for Whisper
  captions.ass       # generated for each render
  output.mp4         # rendered result (overwritten per render)
  waveform.json      # cached peaks for timeline (generated after transcribe)
```

A sweeper task runs hourly in the worker and deletes projects past
`expires_at`. Default TTL: 48 hours. Disable via env var for long-running
local dev work.

## 4. API

### 4.1 REST endpoints

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/projects` | Multipart upload video; returns `{project_id}`, enqueues transcribe job |
| `GET`  | `/api/projects/{id}` | Full state: project + transcript + style + active jobs |
| `PATCH` | `/api/projects/{id}/transcript` | Edit word text / timing / merge / split |
| `PATCH` | `/api/projects/{id}/style` | Replace style JSON |
| `POST` | `/api/projects/{id}/render` | Enqueue render job; returns `{job_id}` |
| `GET`  | `/api/projects/{id}/jobs/{job_id}` | Poll job status (WS fallback) |
| `GET`  | `/api/projects/{id}/source` | Stream source video (HTTP Range supported) |
| `GET`  | `/api/projects/{id}/output` | Download final captioned video |
| `DELETE` | `/api/projects/{id}` | Delete project + all files |

All transcript and style PATCH operations replace the relevant JSONB column
atomically. The frontend holds the authoritative editor state; backend
validates the incoming JSON against the Pydantic schema.

### 4.2 WebSocket

`WS /ws/projects/{id}` — pushes job progress + status changes in real
time. Worker writes progress to Redis pub/sub; the WS handler subscribes
and forwards to clients. REST `GET jobs/{job_id}` exists as a fallback for
clients that can't keep a WS open.

Message shapes:

```json
{ "type": "job_progress", "job_id": "...", "kind": "transcribe",
  "progress": 0.42, "message": "Transcribing 25:12 / 60:00" }

{ "type": "job_finished", "job_id": "...", "kind": "render",
  "status": "done", "result_url": "/api/projects/.../output" }

{ "type": "project_status", "status": "ready" }
```

## 5. Pipelines

### 5.1 Transcription (worker job: `transcribe`)

```
1. Probe source.mp4 (ffprobe) → duration, has-audio check
2. Extract audio:
     ffmpeg -i source.mp4 -ac 1 -ar 16000 -vn audio.wav
3. Load faster-whisper model (cached globally in worker process):
     model = WhisperModel("large-v3", device="cuda", compute_type="float16")
4. Transcribe with word-level timestamps + VAD:
     segments, info = model.transcribe(
         "audio.wav",
         language=None,                  # auto-detect (or user override)
         vad_filter=True,
         word_timestamps=True,
         beam_size=5,
         condition_on_previous_text=True,
     )
5. Stream segments → emit progress over Redis pub/sub
6. Generate waveform.json (downsampled peaks for timeline)
7. Persist transcript JSON + detected language; project.status = "ready"
```

**Notes**
- faster-whisper handles 1hr+ in a single call. No 25 MB chunking needed
  (that limit was specific to the OpenAI Whisper *API*, which we are not
  using).
- Expected throughput on the target GPU: 1 hour of video in ~3–8 min with
  `large-v3` + VAD.
- Dialectal Arabic (Egyptian, Levantine, Gulf) transcribes to MSA-ish
  written form. This is a Whisper limitation; the transcript editor lets
  the user fix it.
- Model size is configurable via `WHISPER_MODEL` env var. Defaults to
  `large-v3`. Fall back to `medium` if GPU memory is constrained.

### 5.2 Rendering (worker job: `render`)

The architectural choice: **generate an `.ass` subtitle file from
`{transcript, style}`, then burn with ffmpeg + libass.** This gives full
styling control with no custom compositor code.

```
1. Load project.transcript + project.style
2. Apply line-wrapping rules (max_words_per_line, max_lines)
   → produce "caption events" (one screen of text, with start/end time)
3. Generate ASS based on animation type:
     "none"           → one event per line
     "word_highlight" → one event per word transition; active word colored
     "karaoke"        → one event per line; \k tags for per-word fill
     "pop_in"         → per-word events with \fad + \fscx scale-up
4. Write captions.ass to project dir
5. Burn captions:
     ffmpeg -y -i source.mp4 \
            -vf "ass=captions.ass:fontsdir=/app/fonts" \
            -c:v libx264 -preset veryfast -crf 20 \
            -c:a copy \
            output.mp4
   Parse stderr "time=HH:MM:SS" → emit progress.
6. Mark job done; push final status + download URL over WS.
```

### 5.3 Shared ASS generation (cross-cutting)

The frontend (`usePreviewAss.ts`) and backend (`services/ass_builder.py`)
both convert `{transcript, style}` → an ASS string. To prevent drift, the
logic is small, pure, and tested on both sides against a shared fixture
file (`docs/ass-fixtures.json`) containing input/expected-output pairs.
Both implementations assert against the same fixtures; divergence breaks
the test loudly.

### 5.4 Failure & recovery

- ARQ retries each failed job once (transient GPU OOM, ffmpeg hiccup).
- On final failure: `jobs.status = "failed"`, `jobs.error` populated, WS
  pushes error to UI.
- Source files are never deleted on render failure — the user can edit and
  re-render.

## 6. Editor UI (Layout C — Tabbed Right Panel)

```
┌──────────────────────────────────────────────┬─────────────────┐
│                                              │ [Transcript] Style Export │
│                                              ├─────────────────┤
│         Video + live caption overlay         │ (active tab     │
│            (libass-wasm preview)             │   contents)     │
│                                              │                 │
│                                              │                 │
├──────────────────────────────────────────────┴─────────────────┤
│ ▶ 0:42 / 3:15                          [Render Video]          │
│ ████░░░░░░░░░ Timeline (zoomable, click to seek)               │
└────────────────────────────────────────────────────────────────┘
```

### 6.1 Video + Live Preview (left, dominant area)

- HTML5 `<video>` streaming from `/api/projects/{id}/source` (Range)
- Caption overlay rendered live by **libass-wasm** parsing the same `.ass`
  that the backend would burn. WYSIWYG.
- Controls: play/pause (space), seek (← →), frame-step (shift + ← →)

### 6.2 Right panel — three tabs

**Transcript tab** (default after load)
- Word-by-word view, grouped into segments
- Click a word → seeks video to its timestamp
- Double-click → inline edit (saves on blur)
- Right-click → menu: split, merge with next, adjust timing, mark inaudible
- Drag a word's edge in the timeline below to retime it
- Ctrl+F search/replace across transcript
- Words with `conf < 0.6` shown faded — visual hint for "Whisper wasn't
  sure, check these"
- The word at the current playhead is highlighted

**Style tab**
- Font: family (bundled fonts dropdown), size, weight, italic
- Color: primary, highlight (active-word color), stroke color + width,
  shadow toggle
- Position: anchor picker (3×3 grid), vertical + horizontal margin sliders
- Animation: None / Word Highlight / Karaoke / Pop-In
- Layout: max words/line, max lines, uppercase toggle
- Preset bar: save current style as preset, load preset
  (presets stored in browser localStorage for v1)
- Every change triggers a debounced live-preview re-render in libass-wasm.
  No backend call; preview is instant.

**Export tab**
- Output resolution (Source / 1080p / 720p)
- Quality (CRF slider 18–28, default 20)
- Filename
- "Render Video" button → `POST /api/projects/{id}/render`
- Below: last render status (timestamp + download button). Each render
  overwrites the previous `output.mp4`; no multi-render history in v1.

### 6.3 Timeline (bottom)

- Waveform from cached `waveform.json` (rendered via wavesurfer.js)
- Caption events drawn as colored blocks above the waveform
- Drag block edges to retime
- Zoom (Ctrl+wheel), horizontal scroll
- Playhead syncs bidirectionally with video

### 6.4 Page flow

```
Upload page (drag-drop)
  → "Transcribing... 34%" progress (WS-driven)
  → Editor
  → [Render Video] → modal: "Rendering... 12%" → "Done. Download"
```

### 6.5 Empty / error states

- No audio detected → friendly error, suggest re-upload
- Transcription failed → error message, "Retry" button
- Render failed → error in Export tab; transcript and style remain intact

## 7. Repo layout

```
auto-captions/
├── docker-compose.yml         # postgres + redis + worker + backend
├── .env.example
├── .gitignore                 # ignores ./data, .superpowers, .venv, node_modules
├── README.md
│
├── backend/
│   ├── pyproject.toml         # uv-managed; fastapi, sqlalchemy, arq,
│   │                          # faster-whisper, ffmpeg-python, pydantic, asyncpg
│   ├── Dockerfile             # CUDA base image; ffmpeg + fonts baked in
│   ├── alembic/               # migrations
│   ├── fonts/                 # Cairo, Noto Sans Arabic, Inter, Anton, Noto Color Emoji
│   └── app/
│       ├── main.py            # FastAPI app factory, lifespan, CORS, WS router
│       ├── config.py          # pydantic-settings (env-driven)
│       ├── db.py              # async engine, session dep
│       ├── models.py          # SQLAlchemy: Project, Job
│       ├── schemas.py         # Pydantic API contracts
│       ├── api/
│       │   ├── projects.py
│       │   ├── transcript.py
│       │   ├── style.py
│       │   ├── render.py
│       │   └── ws.py
│       ├── workers/
│       │   ├── arq_app.py     # WorkerSettings, on_startup loads Whisper
│       │   ├── transcribe.py
│       │   ├── render.py
│       │   └── progress.py    # Redis pub/sub → WS
│       ├── services/
│       │   ├── audio.py       # ffmpeg extract + probe
│       │   ├── whisper.py     # faster-whisper wrapper
│       │   ├── ass_builder.py # transcript + style → .ass
│       │   └── burn.py        # ffmpeg burn-in with progress parsing
│       └── storage/
│           └── local.py       # paths for ./data/projects/{id}/*
│
├── frontend/
│   ├── package.json           # vite, react, typescript, zustand, tailwind,
│   │                          # libass-wasm, wavesurfer.js
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx            # router: /, /editor/:id
│       ├── api/
│       │   ├── client.ts      # fetch wrapper
│       │   └── ws.ts          # WS hook + reconnect
│       ├── pages/
│       │   ├── UploadPage.tsx
│       │   └── EditorPage.tsx
│       ├── editor/
│       │   ├── VideoPreview.tsx     # <video> + libass-wasm overlay
│       │   ├── Timeline.tsx         # wavesurfer + caption blocks
│       │   ├── TabbedPanel.tsx
│       │   ├── TranscriptTab.tsx
│       │   ├── StyleTab.tsx
│       │   ├── ExportTab.tsx
│       │   └── usePreviewAss.ts     # transcript+style → .ass (mirrors backend)
│       ├── stores/
│       │   ├── projectStore.ts
│       │   └── presetsStore.ts      # localStorage-backed
│       └── styles/index.css
│
├── data/                      # gitignored runtime storage
└── docs/superpowers/specs/    # this spec + future specs
```

## 8. Milestones (rough sequencing for the implementation plan)

| # | Milestone | Outcome |
|---|---|---|
| M0 | Scaffolding | docker-compose with postgres + redis; empty FastAPI + Vite skeletons; `/healthz`; GPU check inside worker |
| M1 | Upload → transcribe end-to-end | Upload, worker runs Whisper, transcript stored, browser polls status to "ready". No editor polish. |
| M2 | Editor read-only | Load project, play video, highlight transcript word at playhead. No editing, no styles. |
| M3 | Style tab + live preview | libass-wasm preview; render endpoint produces output.mp4 with ASS burn-in. |
| M4 | Transcript editing | Word edit, split, merge, retime, save. |
| M5 | Animations | `word_highlight`, `karaoke`, `pop_in` on both sides; shared fixture tests. |
| M6 | Timeline + waveform + WS progress | wavesurfer timeline, drag-to-retime, live progress over WS. |
| M7 | Polish | Error states, presets, export options, cleanup sweeper, README. |

## 9. Out of scope (v1)

- User accounts / auth (schema is forward-compatible — drop in for v2)
- Public hosting / deployment (local-only; v2)
- Translation / multi-language captions on one video
- Speaker diarization
- Background music / sound effects detection
- Vertical / aspect-ratio reframing (crop 16:9 → 9:16)
- Custom font upload
- B-roll, sticker overlays, decorative emoji insertion
- Mobile / responsive editor (desktop-first; mobile read-only at best)
- Collaboration / sharing links

## 10. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Frontend ASS preview drifts from backend burn | Shared fixture tests on both sides; small, pure builder functions |
| GPU OOM on long videos with `large-v3` | Model size configurable via `WHISPER_MODEL`; default `large-v3`, fall back to `medium` |
| libass-wasm bundle is large (~3 MB) | Lazy-load on `/editor/*` routes only; acceptable for a desktop creator tool |
| Dialectal Arabic transcribed as MSA | Documented limitation; transcript editor lets the user fix it |
| Disk fills up during dev | Hourly sweeper with 48h TTL; `DELETE /api/projects/{id}` always available; TTL disable env var for long projects |
| Whisper model load time (~10–20s) on worker boot | Loaded once in ARQ `on_startup`, cached for the process lifetime |
| GPU passthrough to Docker on Windows | Documented setup: WSL2 backend + NVIDIA Container Toolkit. README walks through it. |

## 11. Cost summary

- **Per video:** $0 (local GPU, local ffmpeg)
- **Per month:** $0 (no cloud, no APIs, no subscriptions)
- **One-time:** ~$0 — uses existing Windows machine + GPU, existing electricity

For v2 public deployment, costs will be re-evaluated (GPU VPS vs free CPU tier
trade-off).

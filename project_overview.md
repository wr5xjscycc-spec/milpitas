# EchoMind — Project Overview

**Tagline:** *The first early childhood learning platform that listens more than it talks.*

---

## 1. The Problem

Every early learning app delivers the same lesson regardless of whether the child is bored, overwhelmed, or thriving. When sensory stimulation exceeds a child's cognitive capacity, learning collapses — yet no current product detects that moment and responds to it. Teachers also report that reducing documentation load is the single highest-leverage burnout lever, yet developmental documentation still happens manually.

EchoMind solves both from a single play session: real-time adaptive pacing for the child, auto-generated ELOF-aligned observations for the teacher.

---

## 2. What It Is

EchoMind is a web-based early learning platform for ages 3–6. Children move through a skill path of 18 Head Start ELOF-aligned concepts across three domains, with interactive lessons and a Forest world. Five specialized AI agents run behind every session: one watching engagement in real time, one controlling modality switches, one managing curriculum traversal across a concept graph, one generating teacher and parent reports, and one monitoring screen interactions for zone accuracy.

---

## 3. The Five-Agent Architecture

### Agent 1 — Sensor Agent
**Responsibility:** Raw signals → engagement score. No curriculum knowledge, no decisions.

**What it watches:**
- Response latency — milliseconds from prompt to first interaction. Long latency signals cognitive overload.
- Tap tempo variance — rhythm and regularity of touch events. Engaged children explore irregularly; bored children tap mechanically.
- Engagement history — maintains a 90-second baseline established at session start. All subsequent scores are relative to that baseline.

**Output:** Continuous engagement score (0.0–1.0), emitted every 3 seconds. Streamed to frontend via WebSocket `/sessions/{id}/signals`.

---

### Agent 2 — Intervention Agent
**Responsibility:** Decides whether and how to shift the child's experience when engagement degrades.

**Trigger logic:**
- Debounced threshold: score below 0.35 for more than 6 seconds → intervention
- Hard floor: score below 0.15 for 2 seconds → immediate shift
- Cooldown: minimum 45 seconds between interventions to prevent thrashing

**Modality library:**

| Channel | Trigger | What changes |
|---|---|---|
| rhythm_led | Prior reengagement with beat/sound | Background score shifts to rhythmic pattern |
| character_led | Responds to animated faces | Character enters scene, re-invites |
| color_flood | High arousal needed | Scene warms, motion increases briefly then settles |
| quiet_reset | Overwhelm (high latency + silence) | Scene simplifies to one element, animation pauses |
| novelty_drop | Boredom pattern (mechanical tapping) | New element appears unexpectedly |

**Within-session memory:** Tracks which interventions fired and recovery outcomes. Does not repeat failed interventions in the same session.

**Output:** Fires a `modalityShift` event via WebSocket `/sessions/{id}/modality` to the frontend, which applies the shift as a React state change — no reload, no visible cut.

---

### Agent 3 — Curriculum Agent
**Responsibility:** Decides what concept is being targeted and in what order. Owns the concept graph.

**The concept graph — 18 nodes across 3 ELOF domains:**

*Mathematics Development (6 nodes):*
- Counting 1–5 (no prerequisites)
- Counting 6–10 (requires: Counting 1–5)
- Shape Recognition — Circle, Square, Triangle (no prerequisites)
- Size Comparison — Big/Small, More/Less (no prerequisites)
- Pattern Recognition AB (requires: Shape Recognition)
- Pattern Recognition ABC (requires: Pattern Recognition AB)

*Language and Literacy (6 nodes):*
- Phoneme Awareness — Initial Sounds (no prerequisites)
- Rhyme Recognition (requires: Phoneme Awareness)
- Vocabulary — Animal Names (no prerequisites)
- Vocabulary — Color Names (no prerequisites)
- Vocabulary — Action Words (requires: Animal Names)
- Letter Recognition — A, B, C, D, E (no prerequisites)

*Approaches to Learning (6 nodes):*
- Cause and Effect — Physical (no prerequisites)
- Cause and Effect — Social (requires: Cause and Effect Physical)
- Persistence — Try Again After Failure (no prerequisites)
- Curiosity-Following — Self-Directed Exploration (no prerequisites)
- Turn-Taking Awareness (no prerequisites)
- Sequence Understanding — First/Then/Last (requires: Cause and Effect Physical)

**Session planning:** At session start, Agent 3 reads the child profile, selects 2–3 concept nodes in the child's ZPD, and outputs a concept queue. If Agent 2 signals repeated disengagement on a concept, Agent 3 flags it and either re-approaches via a different modality or defers to next session.

**Exercise items:** Each concept node maps to 2–3 authored exercise items in Perseus JSON format (image-radio widget). The backend parses these items at runtime and serves them via `GET /concepts/{id}/items`. No reading is required at any point — all items use label-based answers.

**LLM role:** Claude (`claude-sonnet-4-6`) is called at session start for concept sequencing, and mid-session when a concept is repeatedly failing.

**Mastery tracking:** Correct/incorrect outcomes from `POST /sessions/{id}/grade` update concept mastery status. Mastery states: `not_started`, `learning`, `mastered`, `review`. Readable via `GET /children/{id}/mastery`.

---

### Agent 4 — Memory Agent
**Responsibility:** Persistence and communication. The only agent that writes to the database and generates human-readable output.

**Runs once per session end.**

**What it reads:**
- Agent 1's engagement timeseries and baseline
- Agent 2's intervention log with recovery outcomes
- Agent 3's concept log with Perseus grading outcomes

**What it writes to the DB:**
- Updated child profile: modality preference weights, concept mastery status, XP earned, streak days
- Full session record for audit and trend analysis

**XP and streaks:**
- 10 XP per correct answer; +50 XP per mastered concept
- Streak increments when a child completes a session on consecutive calendar days
- XP levels: Seedling (0–49) → Explorer (50–149) → Thinker (150–349) → Scholar (350–699) → Champion (700–1199) → Genius (1200+)
- Level and XP readable via `GET /children/{id}/stats`

**What it generates via Claude:**

*Teacher summary (plain language, ELOF-mapped):*
> "Mateo showed strong engagement across both math concepts today, completing all counting-to-5 items correctly. He disengaged during rhyme recognition and didn't recover until the character intervention fired. ELOF Mathematics: Counting and Cardinality — progressing. Language/Literacy: Phonological Awareness — needs revisit."

*Parent update (warmer, no jargon):*
> "Mateo had a great session today! He was really into counting and shapes. Tonight you could try counting things at dinner — he's ready for it."

Both are generated with structured output via tool use, stored in the DB, and surfaced in the teacher dashboard.

---

### Agent 5 — Screen Monitor Agent
**Responsibility:** Processes screen interaction frames to compute zone accuracy and cursor entropy.

**What it tracks:**
- Zone accuracy — ratio of taps landing in the correct answer zone
- Miss rate — taps outside any zone (motor difficulty signal)
- Cursor entropy — randomness of movement patterns (attention signal)

**Integration:** Receives frames via WebSocket `/sessions/{id}/screen`. Results feed Agent 1's engagement model and Agent 3's skip logic (high miss rate on a concept → skip for today).

---

## 4. Frontend — What the Child Sees

**Design system:** "Warm Midnight" — background #0E1027, teal #4ECDC4, peach #FFB085, amber #F4C842, sage #7EC8A4, rose #E8A0BF, cream #F5F0E8. Fonts: Quicksand (headings), Nunito Sans (body), Rubik (labels). All icons from lucide-react.

### Start Screen
- EchoMind logo + owl mascot
- Name input → "Start Learning" button → routes to Skill Path
- "Classic Mode" link → goes directly to the classic question view

### Skill Path Screen
- Shows all 18 concept nodes grouped into Math, Language & Literacy, Approaches to Learning
- Each node: label, prerequisite-based lock state, mastery status badge (Locked / Start / In Progress / Mastered / Review)
- Header: child name, XP bar, level name, streak flame
- Tapping an unlocked node starts a lesson for that concept

### Lesson Screen
- Fetches 5 questions from `GET /concepts/{id}/items` (cycles if fewer than 5 items)
- Progress bar (0 / 5 → 5 / 5), heart icons (3 lives)
- Concept name label above the question
- Owl mascot in celebrate/thinking mode after each answer
- 2×2 answer button grid — correct turns green, wrong turns red
- "Continue" or "Finish" button appears after each answer
- Grades submitted to backend via `POST /sessions/{id}/grade` after every answer

### Lesson Complete Screen
- Star rating (1–3 stars based on score)
- Owl in celebrate pose
- "Lesson Complete!" + concept name
- Stats: correct/total, XP earned, mastery status reached
- "Keep Going" → back to Skill Path (re-fetches mastery)
- "View Results" → teacher dashboard

### Forest World Screen
- Full-screen illustrated forest
- Three interactive zones: tree (counting), pond (shapes), cloud (size comparison)
- 3 questions per zone; tapping a zone opens a question modal
- Answering correctly marks the zone with a star; all 3 complete triggers celebration
- Engagement dots (5), star count, level name, multiplier at top
- Receives modality shift overlays (color_flood, quiet_reset, character_led, rhythm_led) via WebSocket

### Classic Mode Screen
- Owl mascot, question text, 4 answer buttons in 2×2 grid
- Star count, level, multiplier, engagement dots in HUD
- Infinite question loop cycling across grades 1–5 (reading, math, grammar, science, geography, history)
- End Session button

### Dashboard Screen (Teacher View)
- Live engagement score with color coding
- Line chart of engagement over the last 30 readings
- Zone accuracy and miss rate progress bars
- Active child name, level, star count, level progress bar
- Live reward feed (stars arriving in real time via WebSocket)
- Three ELOF domain progress bars: Mathematics, Language & Literacy, Approaches to Learning
- Teacher summary card (shows "Generating..." until session ends, then displays Agent 4's output)
- Parent update section below teacher summary

### Reward Toast
- Appears at top when a star reward is earned; fades out automatically

---

## 5. Tech Stack

**Frontend:**
- Vite + React 19 + TypeScript
- Framer Motion for animation
- Zustand for shared session state
- lucide-react for all icons
- recharts for the engagement line chart
- WebSockets for real-time agent communication (signals, screen, rewards, modality)

**Backend:**
- FastAPI (Python) — async, WebSocket native
- LangGraph for agent orchestration
- Claude `claude-sonnet-4-6` via Anthropic SDK (Agents 2, 3, 4)
- Free model fallback (Claude Haiku) when primary is rate-limited; Anthropic key is fallback only
- PostgreSQL + SQLAlchemy for child profiles and session logs
- Alembic for database migrations

**Key endpoints:**
- `POST /sessions` — start session (runs Agent 3 ZPD selection, slow ~3s LLM call)
- `POST /sessions/{id}/grade` — submit answer (updates mastery, XP)
- `POST /sessions/{id}/end` — end session (triggers Agent 4)
- `GET /sessions/{id}/summary` — teacher summary + parent update (poll after session end)
- `GET /concepts/{id}/items` — parsed exercise items for a concept
- `GET /children/{id}/mastery` — all concept mastery statuses
- `GET /children/{id}/stats` — XP, streak, level name, XP to next level
- `GET /children/{id}/game-state` — total stars, session stars, active power-ups
- `GET /children/{id}/level` — level name, stars in level, stars to next
- `WS /sessions/{id}/signals` — engagement score stream
- `WS /sessions/{id}/screen` — screen frame input/output
- `WS /sessions/{id}/game/rewards` — star reward events
- `WS /sessions/{id}/modality` — modality shift commands

---

## 6. Data Flow Per Session

```
Child opens app → enters name → session created
    → Agent 4 loads child profile
    → Agent 3 selects ZPD concept queue

Child on Skill Path:
    → Taps concept → LessonScreen loads items from /concepts/{id}/items
    → Answers 5 questions → each graded via POST /sessions/{id}/grade
    → Agent 3 updates mastery
    → LessonComplete shows XP earned and mastery status
    → "Keep Going" re-fetches mastery → Skill Path reflects updated state

Every 3 seconds:
    → Agent 1 emits engagement score → frontend updates engagement dots
    → Agent 2 checks threshold → fires modality shift if triggered
    → Frontend receives shift via WS → applies overlay without reload

Session end:
    → Agent 4 reads full session log
    → Writes XP, streak, mastery to DB
    → Calls Claude → generates teacher summary + parent update
    → Dashboard polls /sessions/{id}/summary until content arrives
```

---

## 7. What Is Descoped

The following items from the original spec are explicitly not built in this version:

- **VAD / microphone input** — `@ricky0123/vad` was removed. Engagement is computed from response latency and tap patterns only.
- **Tone.js generative audio** — No audio engine. Background music and rhythm interventions are visual only.
- **Perseus renderer** — `@khanacademy/perseus` is not integrated. Items are served in Perseus JSON format and rendered via a custom parser in the backend.
- **Ocean and Sky worlds** — Only Forest World is built. The Skill Path + Lesson flow covers Language and Approaches to Learning concepts without a dedicated world.
- **Authentication** — Child ID is derived from the entered name. No login, no accounts.
- **Multiple children in one session** — Single child per session.
- **Teacher dashboard class roster** — Dashboard shows one active child's data. No multi-child view or modality radar chart.
- **Docker Compose** — Not set up. Backend runs locally via uvicorn; frontend via Vite dev server.

---

## 8. Demo Flow (5 Minutes)

1. Open the app → enter a child's name → land on the Skill Path
2. Tap "Counting 1–5" (first unlocked concept) → 5-question lesson starts
3. Answer questions — see owl react, hearts decrement on wrong, progress bar fill
4. Finish the lesson → Lesson Complete shows XP earned and mastery status
5. "Keep Going" → Skill Path now shows Counting 1–5 as Mastered, Counting 6–10 unlocked
6. Switch to Forest World → show engagement dots, tap zones, see modality overlay fire
7. End session → dashboard shows live Agent 4 summary generating

Every agent is visible and its output is legible to a non-technical judge.

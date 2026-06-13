# EchoMind — Project Overview

**Tagline:** *The first early childhood learning platform that listens more than it talks.*

---

## 1. The Problem

Every early learning app delivers the same lesson regardless of whether the child is bored, overwhelmed, or thriving. When sensory stimulation exceeds a child's cognitive capacity, learning collapses — yet no current product detects that moment and responds to it. Teachers also report that reducing documentation load is the single highest-leverage burnout lever, yet developmental documentation still happens manually.

EchoMind solves both from a single play session: real-time adaptive pacing for the child, auto-generated ELOF-aligned observations for the teacher.

---

## 2. What It Is

EchoMind is a web-based early learning platform for ages 3–6. Children move through a journey-style skill path (Khan Academy structure, Duolingo reward system) across 18 Head Start ELOF-aligned concepts in three domains. Six specialized AI agents run behind every session: one watching engagement in real time, one controlling modality switches, one managing curriculum traversal across a concept graph, one generating teacher and parent reports, one monitoring screen interactions for zone accuracy, and one generating fresh questions for every lesson via Claude Haiku.

---

## 3. The Six-Agent Architecture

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

**Output:** Fires a `modalityShift` event via WebSocket `/sessions/{id}/modality` to the frontend, applied as a React state change — no reload, no visible cut.

---

### Agent 3 — Curriculum Agent
**Responsibility:** Decides what concept is being targeted and in what order. Owns the concept graph. Advances or defers concepts based on real-time grade outcomes.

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

**Session planning:** At session start, Agent 3 reads the child profile, selects 2–3 concept nodes in the child's Zone of Proximal Development, and outputs a concept queue. If a child misses 2 out of their last 3 grades on a concept, Agent 3 defers it and re-sequences via LLM. If Agent 5's screen data shows a high zone miss rate on a concept for two consecutive frames, Agent 3 also defers.

**Mastery thresholds:** Agent 3 advances a concept in the session queue when 2 of the last 3 grades are correct. Permanent mastery (persisted to DB by Agent 4) requires 3 correct answers in the session. Both thresholds are configurable class attributes.

**LLM role:** `CONCEPT_SEQUENCING` task — called at session start and on each defer event. Routes to `openai/gpt-oss-120b:free` by default.

---

### Agent 4 — Memory Agent
**Responsibility:** Persistence and communication. The only agent that writes to the database and generates human-readable output. Runs once per session end.

**What it reads:**
- Agent 1's engagement timeseries and baseline
- Agent 2's intervention log with recovery outcomes
- Agent 3's concept log and grade results

**What it computes and persists to DB:**
- Updated concept mastery: `not_started → progressing → mastered → needs_revisit`
- Updated modality preference weights (exponential moving average from intervention outcomes)
- XP earned: 10 XP per correct answer + 50 XP per concept that newly reaches `mastered` this session (no double-counting on repeat sessions)
- Streak days: increments when the session falls on the day after the child's last session date; resets to 1 if a day is skipped
- Session record for audit and trend analysis

**XP levels:**

| XP Range | Level Name |
|---|---|
| 0–49 | Seedling |
| 50–149 | Explorer |
| 150–349 | Thinker |
| 350–699 | Scholar |
| 700–1199 | Champion |
| 1200+ | Genius |

**What it generates via LLM:**

*Teacher summary (plain language, ELOF-mapped):*
> "Mateo showed strong engagement across both math concepts today, completing all counting-to-5 items correctly. He disengaged during rhyme recognition and didn't recover until the character intervention fired. ELOF Mathematics: Counting and Cardinality — progressing. Language/Literacy: Phonological Awareness — needs revisit."

*Parent update (warmer, no jargon):*
> "Mateo had a great session today! He was really into counting and shapes. Tonight you could try counting things at dinner — he's ready for it."

Both are generated with structured output via tool use, stored in the DB, and surfaced in the teacher dashboard. `TEACHER_SUMMARY` and `PARENT_UPDATE` tasks route to `openai/gpt-oss-120b:free` by default.

---

### Agent 5 — Screen Monitor Agent
**Responsibility:** Processes screen interaction frames to compute zone accuracy and cursor entropy.

**What it tracks:**
- Zone accuracy — ratio of taps landing in the correct answer zone
- Miss rate — taps outside any zone (motor difficulty signal)
- Cursor entropy — randomness of movement patterns (attention signal)

**Gamification integration:** Zone accuracy triggers star rewards (zone_ace, cursor_explorer, hot_streak_zone) published via Redis pub/sub → frontend reward feed.

**Curriculum integration:** Two consecutive frames with miss rate > 60% on the same concept → Agent 3 defers that concept for the session.

**Input/output:** Receives frames via WebSocket `/sessions/{id}/screen`. Latest sample readable at `GET /sessions/{id}/screen/latest`.

---

### Agent 6 — Question Generator Agent *(new)*
**Responsibility:** Generates a fresh batch of 5 text-and-emoji questions for every lesson using Claude Haiku. No static question bank — every lesson is unique.

**How it works:**
1. On `POST /sessions/{sid}/questions`, the API calls `QuestionGeneratorAgent.generate(concept_id, mastery_level, prior_wrong_answers, child_age)`
2. Checks Redis cache at `qgen:{concept_id}:{mastery_level}` (TTL 3600s) — returns cached batch if present
3. Builds a prompt with the concept's ELOF domain, learning goal, mastery level, child age (3–6), and any prompts the child got wrong this session (to avoid repeating failures)
4. Calls Claude Haiku via the `QUESTION_GENERATION` LLM task (routes to `anthropic/claude-haiku-4-5-20251001`)
5. Validates the 5-question batch against a strict Pydantic schema; retries once on failure; falls back to deterministic seed questions if both attempts fail
6. Caches and returns the batch

**Question types:**

| Type | Description | Example |
|---|---|---|
| `multiple_choice` | Prompt + 4 text/emoji options | "Which number comes after 3? → 2 / 4 / 7 / 1" |
| `fill_blank` | Sentence with blank + 4 word chips | "A dog says ___ → woof / meow / moo / oink" |
| `true_false` | Statement + True / False buttons | "A square has 4 sides." |
| `order_sequence` | 3–4 items to tap in correct order | "Put in order: First / Last / Then" |

**Schema:**
```json
{
  "type": "multiple_choice | fill_blank | true_false | order_sequence",
  "prompt": "string",
  "options": ["string"],
  "correct_index": 0,
  "correct_order": [0, 2, 1],
  "explanation": "one sentence Echo says after a wrong answer"
}
```

`correct_index` is used by `multiple_choice`, `fill_blank`, and `true_false`. `correct_order` is used by `order_sequence`. The frontend grades client-side from this schema and submits outcomes to `POST /sessions/{sid}/grade` with synthetic `item_id` values (`gen_{concept_id}_q{n}`).

**LLM task routing:** `QUESTION_GENERATION → anthropic/claude-haiku-4-5-20251001` (fast, cheap, reliable for structured output via tool use).

---

## 4. Gamification — Duolingo Reward System

EchoMind uses a two-layer gamification system:

### Session-Level Stars (GamificationEngine, Redis-backed)
Real-time star rewards fire on grading events and are published via WebSocket to the frontend reward feed:

| Star Type | Trigger | Value |
|---|---|---|
| speed | Correct answer within 10 seconds | +15 |
| lightning | Correct answer within 3 seconds | +20 |
| double_tap | Two correct answers within 60 seconds | +25 |
| hat_trick | Three correct answers within 90 seconds | +50 |
| streak | 5+ consecutive correct answers | +20 × streak count |
| comeback | Correct after an incorrect on same concept | +30 |
| bounce_back | Correct within 30s of a modality shift | +30 |
| explorer_star | Correct in a domain not visited recently | +35 |
| zone_ace | Perfect zone accuracy, single zone | +20 |
| cursor_explorer | 4+ zones visited in one screen frame | +15 |
| hot_streak_zone | 3 consecutive zone_ace events | +25 |
| focus | 10 consecutive high-engagement ticks | +10 |
| zen | 10 consecutive focus windows | +30 |
| night_owl | Correct answer after 7pm | +15 |
| early_bird | Correct answer before 9am | +15 |
| brave | Answering a concept with 2+ prerequisites | +25 |

Combos fire when 2+ stars arrive on a single grade event. Multipliers stack up to 3× with sustained engagement.

Power-ups (shield, double_stars, star_magnet, time_warp, rainbow_burst) are granted by the engine and expire within the session.

### XP + Streak (DB-persisted, Agent 4)
Per-session XP and streak are computed by Agent 4 at session end and written to `child_profiles`:
- **10 XP** per correct answer
- **50 XP** per concept newly mastered this session (not double-counted across sessions)
- **Streak** increments on consecutive calendar days; resets on gap

### Duolingo-Style Celebrations (Frontend)
- Correct answer → green flash + "+10 XP" float-up animation
- Lesson complete → confetti burst + XP total
- Concept mastered → Echo mascot spin + "You mastered it!"
- Streak milestone (3, 7, 14 days) → full-screen `StreakCelebration` overlay

---

## 5. Frontend — What the Child Sees

**Design system:** "Warm Midnight" — background #0E1027, teal #4ECDC4, peach #FFB085, amber #F4C842, sage #7EC8A4, rose #E8A0BF, cream #F5F0E8. Fonts: Quicksand (headings), Nunito Sans (body), Rubik (labels). All icons from lucide-react.

### Start Screen
- EchoMind logo + Echo owl mascot
- Name input → "Start Learning" button → routes to Domain Hub
- Links to Forest World and Classic Mode

### Domain Hub *(new)*
- Three large cards: Mathematics, Language & Literacy, Approaches to Learning
- Each card shows: domain icon, mastered count (e.g. "3 / 6 concepts"), flame + streak
- Persistent bottom bar: flame icon + streak count, lightning + XP total
- Tapping a card opens that domain's Snake Path

### Snake Path *(new)*
- Vertically scrollable winding path, one circular node per concept (6 per domain)
- Nodes connect with a curved line alternating left-right as you scroll
- Node states:

| State | Visual |
|---|---|
| Locked | Grey, padlock icon; tap shows unlock requirement |
| Available | Domain-color glow, pulsing ring (framer-motion), tappable |
| In Progress | Partial crown icon, XP progress visible |
| Mastered | Gold filled crown, shimmer effect, tappable for review XP |

- Mastery statuses from the API (`not_started`, `learning`, `mastered`, `review`) map directly to node visual states

### Lesson Screen *(redesigned)*
- Fetches 5 AI-generated questions from `POST /sessions/{sid}/questions` on mount
- Renders each question with `QuestionCard` component — handles all 4 question types
- On correct answer: `XPFloatUp` shows "+10 XP" float-up, grade submitted with `outcome: correct`
- On wrong answer: Echo's explanation hint displayed (one sentence from question schema), grade submitted with `outcome: incorrect`
- No hearts or lives — children can attempt freely
- Progress bar (0 / 5 → 5 / 5)
- After 5 questions: calls `onComplete(conceptId, correctCount, 5)`

### QuestionCard Component *(new)*
- `multiple_choice`: 4 tappable text buttons, green/red flash on answer
- `fill_blank`: sentence with `___` blank + 4 word chips below
- `true_false`: two large buttons (True / False)
- `order_sequence`: items displayed shuffled; child taps in sequence; checks against `correct_order`
- After wrong answer: explanation text from Echo

### Lesson Complete Screen *(updated)*
- Star rating (1–3 stars based on score)
- Echo in celebrate pose
- XP earned this lesson displayed
- Current streak fetched from `/children/{id}/stats`; streak milestone overlay if 3, 7, or 14 days
- "Keep Going" → back to Snake Path (re-fetches mastery)
- "View Results" → teacher dashboard

### Forest World Screen
- Full-screen illustrated forest
- Three interactive zones: tree (counting), pond (shapes), cloud (size comparison)
- 3 questions per zone; answering correctly marks the zone with a star
- Receives modality shift overlays (color_flood, quiet_reset, character_led, rhythm_led) via WebSocket

### Classic Mode Screen
- Owl mascot, question text, 4 answer buttons in 2×2 grid
- Star count, level, multiplier, engagement dots in HUD
- Infinite question loop cycling across grades 1–5 subject areas
- End Session button

### Dashboard Screen (Teacher View)
- Live engagement score with color coding
- Line chart of engagement over the last 30 readings
- Zone accuracy and miss rate progress bars
- Active child name, level, star count, level progress bar
- Live reward feed (stars arriving in real time via WebSocket)
- Three ELOF domain progress bars
- Teacher summary card (shows "Generating..." until session ends, then displays Agent 4's output)
- Parent update section below teacher summary

---

## 6. Tech Stack

**Frontend:**
- Vite + React 19 + TypeScript
- Framer Motion for animation
- Zustand for shared session state (`xp`, `streak`, `sessionId`, `childId`, `addXP`, `setStreak`)
- lucide-react for all icons
- recharts for the engagement line chart
- WebSockets for real-time agent communication (signals, screen, rewards, modality, combos)

**Backend:**
- FastAPI (Python) — async, WebSocket native
- LangGraph for agent orchestration (curriculum sequencing node + memory processing node)
- Six specialized agents, each with a single responsibility
- PostgreSQL + SQLAlchemy (ORM) + Alembic for database migrations
- Redis for real-time session state, pub/sub event bus, question cache, gamification state

**LLM routing:**

| Task | Default Route |
|---|---|
| `QUESTION_GENERATION` | `anthropic/claude-haiku-4-5-20251001` |
| `CONCEPT_SEQUENCING` | `openai/gpt-oss-120b:free` |
| `TEACHER_SUMMARY` | `openai/gpt-oss-120b:free` |
| `PARENT_UPDATE` | `openai/gpt-oss-120b:free` |
| `INTERVENTION_DISAMBIGUATION` | `openai/gpt-oss-20b:free` |

All routes are configurable via `.env` / `Settings`. Provider selection is automatic: `anthropic/` prefix → Anthropic SDK (tool-use structured output); otherwise → OpenRouter (JSON schema structured output); `selftrained` → local Ollama.

**Database schema:**

| Table | Key columns |
|---|---|
| `child_profiles` | `child_id`, `concept_mastery` (JSONB), `modality_weights` (JSONB), `total_xp`, `streak_days`, `last_session_date`, `avg_session_depth_s` |
| `session_records` | `session_id`, `child_id`, `grade_results` (JSONB), `engagement_timeseries` (JSONB), `intervention_log` (JSONB) |
| `teacher_summaries` | `session_id`, `child_id`, `text`, `elof_mappings` (JSONB) |
| `parent_updates` | `session_id`, `child_id`, `text` |

---

## 7. API Reference

**Session lifecycle:**
- `POST /sessions` — create session, runs Agent 3 ZPD selection
- `POST /sessions/{id}/questions` — generate 5 AI questions for a concept (Agent 6)
- `POST /sessions/{id}/grade` — submit answer outcome (`correct | incorrect | skipped`)
- `POST /sessions/{id}/end` — end session, triggers Agent 4 (memory + summaries)
- `GET /sessions/{id}/summary` — teacher summary + parent update (poll after end)
- `GET /sessions/{id}/screen/latest` — latest screen interaction sample
- `GET /sessions/{id}/rewards` — list of star reward events
- `GET /sessions/{id}/powerups` — active power-ups

**Child data:**
- `GET /children/{id}/mastery` — concept mastery map (values: `not_started`, `learning`, `mastered`, `review`)
- `GET /children/{id}/stats` — `streak_days`, `total_xp`, `level_name`, `xp_to_next`
- `GET /children/{id}/game-state` — total stars, session stars, streaks, multiplier, badges
- `GET /children/{id}/level` — level name, stars in level, stars to next level
- `GET /children/{id}/profile` — full child profile

**Curriculum:**
- `GET /concepts/{id}/items` — parsed Perseus exercise items for a concept (legacy fallback)

**WebSockets:**
- `WS /sessions/{id}/signals` — engagement score stream (input: SignalFrame, output: EngagementSample)
- `WS /sessions/{id}/screen` — screen frame input/output
- `WS /sessions/{id}/modality` — modality shift commands
- `WS /sessions/{id}/game/rewards` — star reward events
- `WS /sessions/{id}/game/combos` — combo events

---

## 8. Data Flow Per Session

```
Child opens app → enters name → Start Screen
    → "Start Learning" → Domain Hub

Child on Domain Hub:
    → Taps a domain → Snake Path loads
    → Fetches /children/{id}/mastery and /children/{id}/stats
    → Shows 6 concept nodes with correct lock/available/mastered states

Child taps an available concept node:
    → POST /sessions/{sid}/questions → Agent 6 calls Claude Haiku
    → Returns 5 fresh questions (cached in Redis for session)
    → LessonScreen mounts with question batch

Child answers 5 questions:
    → QuestionCard renders each question type
    → On answer: XPFloatUp shows, grade submitted to POST /sessions/{sid}/grade
    → Agent 3 logs grade, checks mastery threshold, advances concept queue if mastered
    → GamificationEngine fires star rewards via Redis pub/sub

Lesson ends:
    → LessonComplete shows XP earned, streak, star rating
    → StreakCelebration fires if milestone (3 / 7 / 14 days)
    → "Keep Going" → Snake Path re-fetches mastery, newly unlocked nodes animate in

Every 3 seconds during session:
    → Agent 1 emits engagement score → frontend engagement dots update
    → Agent 2 checks threshold → fires modality shift if triggered
    → Frontend applies overlay via WebSocket without reload

Session end:
    → Agent 4 reads full session log from Redis
    → Computes concept mastery, XP (new only), streak
    → Writes to child_profiles in DB
    → Calls LLM → generates teacher summary + parent update
    → Stores in teacher_summaries and parent_updates tables
    → Dashboard polls /sessions/{id}/summary until content arrives
```

---

## 9. What Is Descoped

- **VAD / microphone input** — Engagement is computed from response latency and tap patterns only.
- **Tone.js generative audio** — No audio engine. Rhythm interventions are visual-only.
- **Perseus renderer** — `@khanacademy/perseus` is not integrated. Questions are AI-generated by Agent 6. Legacy Perseus JSON items exist in `data/perseus_items/` and are served via `GET /concepts/{id}/items` as a fallback only.
- **Hearts / lives system** — Removed. Children answer freely with no penalty for wrong answers.
- **Ocean and Sky worlds** — Only Forest World is built alongside the Snake Path journey.
- **Authentication** — Child ID is derived from the entered name. No login, no accounts.
- **Multiple children in one session** — Single child per session.
- **Teacher dashboard class roster** — Dashboard shows one active child's data only.
- **Docker Compose** — Not set up. Backend runs locally via `uvicorn`; frontend via `vite dev`.

---

## 10. Demo Flow (5 Minutes)

1. Open the app → enter a child's name → land on the Domain Hub
2. Tap "Mathematics" → Snake Path shows 6 concept nodes (Counting 1–5 available, others locked)
3. Tap "Counting 1–5" → 5 AI-generated questions load (different every time)
4. Answer questions — see QuestionCard types, XP float-up on correct, Echo's hint on wrong
5. Finish the lesson → Lesson Complete shows XP earned and star rating
6. "Keep Going" → Snake Path now shows Counting 1–5 mastered (gold crown), Counting 6–10 unlocked
7. Switch to Forest World → show engagement dots, tap zones, see modality overlay fire
8. End session → teacher dashboard shows live Agent 4 summary generating

All six agents are visible and their outputs are legible to a non-technical reviewer.

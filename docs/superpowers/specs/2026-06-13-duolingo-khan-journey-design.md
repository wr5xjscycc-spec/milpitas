# EchoMind — Duolingo/Khan Academy Journey Redesign

**Date:** 2026-06-13
**Status:** Approved

---

## Overview

Transform EchoMind's flat concept grid into a journey-style learning app with three separate domain paths (Khan Academy structure), Duolingo-style rewards (XP, streaks, crowns), text-based questions generated dynamically by a new LangGraph agent, and no hearts/lives system.

Target audience: ages 3–6. No generated images — all content uses text and emoji.

---

## 1. Navigation & Path UI

### Domain Hub (replaces current StartScreen → PathScreen flow)
After child profile selection, the user lands on a **Domain Hub** screen — three large cards:
- Mathematics
- Language & Literacy
- Approaches to Learning

Each card shows: domain icon, mastered count (e.g. "3 / 6 concepts"), current streak flame.

A **persistent bottom bar** across all screens shows: flame icon + streak count, XP total.

### Snake Path (per domain)
Each domain has its own scrollable screen: a vertical winding snake path of circular nodes, one per concept (6 nodes per domain, 18 total across all three paths). Nodes connect with a thick curved line that alternates left-right as you scroll down.

**Node states:**
| State | Visual |
|---|---|
| Locked | Grey, padlock icon; tap shows unlock requirement |
| Available | Domain-color glow, pulsing ring, tappable |
| In Progress | Partially filled crown icon, shows XP toward mastery |
| Mastered | Filled gold crown, gold shimmer, tappable for review XP |

### Unchanged
- StartScreen (child profile selection) stays as-is
- LessonComplete screen stays, updated to show XP earned + streak status
- Dashboard (teacher summary) stays as-is

---

## 2. Question Types & Schema

All questions are text + emoji only. Four types, all rendered from a typed JSON schema.

### Types

**`multiple_choice`**
Prompt + 4 text/emoji options, one correct.
Example: *"Which number comes after 3?"* → `2 / 4 / 7 / 1`

**`fill_blank`**
Sentence with one blank + 4 tappable word-bank chips below.
Example: *"A dog says ___"* → `woof / meow / moo / oink`

**`true_false`**
Statement + two large buttons: True / False.
Example: *"A square has 4 sides."*

**`order_sequence`**
3–4 items displayed out of order; child taps them in correct sequence.
Example: *"Put these in order:"* → `First / Last / Then`

### Schema (returned by Agent 6)
```json
{
  "type": "multiple_choice | fill_blank | true_false | order_sequence",
  "prompt": "string",
  "options": ["string"],
  "correct_index": 0,
  "correct_order": [0, 2, 1, 3],
  "explanation": "string (one sentence, Echo speaks after wrong answer)"
}
```

`correct_index` is used by `multiple_choice`, `fill_blank`, and `true_false`. `correct_order` is used by `order_sequence` (an array of indices representing the correct sequence). The unused field is null for each type.

The frontend renders the correct component based on `type` only — never parses content. Batch size: 5 questions per lesson.

---

## 3. Agent 6 — Question Generator

### Architecture decision
Agent 6 is a **standalone async class** (`QuestionGeneratorAgent`), NOT wired into the LangGraph graph. The existing graph routes at START based on `GraphAction` (INITIAL_SEQUENCE / RE_SEQUENCE / END_SESSION) — question generation is per-lesson, not a session lifecycle event. Adding it to the graph would require a new action and route but provides no benefit since question generation has no state dependencies on the graph. The API endpoint calls it directly.

### Location
New file: `echomind/agents/agent6_question_generator.py`

### Model
`claude-haiku-4-5-20251001` — fast and cheap for per-lesson generation.

### Input
```python
{
  "concept_id": str,
  "mastery_level": "not_started | learning | review | mastered",
  "prior_wrong_answers": list[str],  # prompts child got wrong this session
  "child_age": int  # always 3-6
}
```

### Behavior
1. Builds system prompt with: concept ELOF domain, learning goal, 4 question type definitions, age-appropriate language guidelines, `prior_wrong_answers` to avoid repeating
2. Calls Claude with structured output (Pydantic schema)
3. On validation failure: retries once
4. On second failure: returns 5 fallback questions hard-coded per concept (simple multiple_choice, no LLM required)
5. Returns batch of 5 validated question objects

### New API endpoint
`POST /sessions/{session_id}/questions`
- Calls `QuestionGeneratorAgent` directly
- Returns 5-question batch
- Caches result in Redis keyed by `session:{session_id}:questions:{concept_id}`
- Re-requests within same session+concept return cached batch (no re-generation)

### Grading (client-side)
The frontend already does client-side grading (existing pattern from Perseus items). Generated questions carry `correct_index` / `correct_order` in the cached batch. The frontend compares the child's answer, then calls the existing `POST /sessions/{sid}/grade` endpoint with:
```json
{ "session_id": "...", "concept_id": "...", "item_id": "gen_counting_1_5_q0", "outcome": "correct|incorrect", "t": "..." }
```
`item_id` uses the synthetic pattern `gen_{concept_id}_q{n}`. The grade endpoint records it in `session_records.grade_results` (JSONB) — no lookup needed.

---

## 4. Reward System

No hearts/lives. XP + streaks + crowns only.

### XP
| Action | XP |
|---|---|
| Correct on first try | +10 |
| Correct after one wrong | +5 |
| Lesson completed | +20 bonus |
| Concept mastered (4/5 correct) | +50 crown bonus |

XP stored in existing `child_profiles.xp` column.

### Streak
- Tracked in existing `child_profiles.streak` column
- Increments when first lesson of the day is completed
- Displayed as flame icon on bottom bar
- Milestone celebrations at 3, 7, 14 days (full-screen animation)

### Crown / Mastery
- Mastery threshold: 4/5 correct in a lesson
- Mastered concept node on snake path gets a gold crown
- Stored in existing `concept_mastery` table

### Celebration moments (CSS + emoji + mascot, no images)
| Trigger | Animation |
|---|---|
| Correct answer | Green flash + "+10 XP" float-up |
| Lesson complete | Confetti burst + XP total |
| New crown | Echo mascot spin + "You mastered it!" |
| Streak milestone | Full-screen celebration with streak number |

---

## 5. Data Flow

1. **Domain selected** → snake path fetches `GET /children/{id}/mastery` + `GET /children/{id}/stats`
2. **Node tapped** → `POST /sessions/{session_id}/questions` → Agent 6 calls Claude → 5 questions returned + cached → LessonScreen mounts
3. **Answer submitted** → `POST /sessions/{session_id}/grade` → returns `correct: bool` → XP updated → float-up animation
4. **Lesson ends** → mastery updated → crown applied if mastered → LessonComplete shows XP + streak
5. **Streak check** → backend checks if first lesson today → increments if yes → returns `streak_milestone: bool` → milestone celebration if triggered
6. **Return to path** → snake path re-fetches mastery → newly unlocked nodes animate in

---

## 6. Verified Codebase Facts

- `child_profiles.total_xp` — confirmed `Mapped[int]`, default 0
- `child_profiles.streak_days` — confirmed `Mapped[int]`, default 0
- `child_profiles.last_session_date` — confirmed `Mapped[str | None]`, used for streak day check
- `concept_mastery` — JSONB column on `child_profiles` (NOT a separate table)
- `GET /children/{child_id}/mastery` — confirmed, returns `{child_id, mastery: dict}`
- `GET /children/{child_id}/stats` — confirmed, returns `{streak_days, total_xp, level_name, xp_to_next}`
- `POST /sessions/{sid}/grade` — accepts `GradeResult(session_id, t, concept_id, item_id, outcome, latency_ms)`; `outcome` is `GradeOutcome` enum: `correct|incorrect|skipped`
- Redis — confirmed wired via `redis.asyncio`, available via `Depends(get_redis)`
- LangGraph graph — two nodes: `curriculum_sequencing` and `memory_processing`; routes at START via action enum

## 7. What Does NOT Change

- Agents 1–5 (sensor, intervention, curriculum, report, screen monitor) — untouched
- LangGraph graph structure — no modifications
- Database schema — existing columns are sufficient, no migration needed
- Backend FastAPI structure — one new endpoint added, no existing ones modified
- LessonComplete screen — minor update to display XP earned
- Dashboard / teacher summary — untouched

---

## 8. Files Affected — Disjoint Agent Ownership

**Agent A — Backend** (owns all of these, touches nothing in frontend):
- `echomind/agents/agent6_question_generator.py` (new)
- `echomind/api/app.py` — add `POST /sessions/{sid}/questions` endpoint only
- `echomind/schemas/models.py` — add `GeneratedQuestion` and `QuestionBatch` Pydantic models

**Agent B — Frontend Screens** (owns all of these, touches nothing in backend):
- `frontend/src/screens/DomainHub.tsx` (new)
- `frontend/src/screens/SnakePath.tsx` (new)
- `frontend/src/screens/LessonComplete.tsx` — add XP earned + streak display
- `frontend/src/App.tsx` — add DomainHub + SnakePath to view router (ONLY this agent touches App.tsx)
- `frontend/src/api/client.ts` — add `fetchQuestions()` and `fetchStreak()` API calls

**Agent C — Frontend Components + State** (owns all of these, touches nothing in backend or screens):
- `frontend/src/components/QuestionCard.tsx` (new — renders all 4 question types)
- `frontend/src/components/XPFloatUp.tsx` (new)
- `frontend/src/components/StreakCelebration.tsx` (new)
- `frontend/src/screens/LessonScreen.tsx` — consume question batch from API, use QuestionCard
- `frontend/src/stores/session.ts` — add XP + streak state
- `frontend/src/styles/tokens.css` — add reward animation CSS variables

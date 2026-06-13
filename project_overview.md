Now I have everything needed. Let me write the full project outline.

---

# EchoMind — Full Project Outline

**Tagline:** *The first early childhood learning platform that listens more than it talks.*

---

## 1. The Problem in One Paragraph

Every early learning app today delivers the same lesson to every child regardless of whether they're bored, overwhelmed, or thriving. The central tension in early childhood edtech is that when sensory stimulation exceeds a child's available cognitive capacity, learning collapses — yet no current product detects that moment and responds to it. Simultaneously, teachers report that reducing non-teaching administrative load is the single most impactful lever for burnout prevention, and documentation of child development still happens manually via clipboards and running records. EchoMind solves both from a single play session: a real-time adaptive experience for the child, and auto-generated developmental observations for the teacher — zero extra work required from either.

---

## 2. What It Is

EchoMind is a web-based early learning platform for ages 3–6. Children play through short audio-visual concept worlds — no reading required at any point. While they play, four specialized AI agents run in parallel: one watching engagement signals in real time, one controlling modality switching and pacing, one managing curriculum traversal across a Head Start ELOF-aligned concept graph, and one building a persistent child profile that generates teacher and parent reports after each session. The child experience adapts inside the moment. The teacher gets a developmental summary they didn't have to write.

---

## 3. The Four-Agent Architecture

### Agent 1 — Sensor Agent
**Responsibility:** Raw signal → engagement state. No decisions, no curriculum knowledge.

**What it watches (all passive, mic + touch only):**
- **Vocal energy** — using `@ricky0123/vad`, a browser-native VAD library built on the Silero ONNX model, running entirely on-device. The VAD library runs in real-time on microphone input in the browser via a callback-based API, firing `onSpeechStart` and `onSpeechEnd` events with per-frame probability scores. A child who is engaged vocalizes — they narrate, laugh, repeat things back. Silence is the first dropout signal.
- **Response latency** — milliseconds between when the app presents a prompt and when the child first interacts. Response latency is a reliable measure of cognitive load — where task completion time exceeding expected windows indicates the learner is experiencing a dilemma or overload.
- **Tap tempo variance** — the rhythm and regularity of touch events. Engaged children explore irregularly. Bored children tap mechanically. Overwhelmed children stop or repeat the same tap.

**Output:** A continuous engagement score (0.0–1.0) relative to the child's session baseline, updated every 3 seconds. Also maintains a baseline established in the first 90 seconds of each session — because tired-after-school engagement looks different from morning engagement.

**Tech:** Web Audio API `AnalyserNode` for RMS energy, `@ricky0123/vad` for speech detection, touch event timestamps from React event handlers. Emits to a shared Zustand state store.

---

### Agent 2 — Intervention Agent
**Responsibility:** Decides *whether* and *how* to shift the child's experience when engagement degrades. Owns the modality library.

**Trigger logic:**
- Debounced threshold: engagement score drops below 0.35 for more than 6 seconds → fire intervention
- Hard floor: score drops below 0.15 for 2 seconds → immediate scene shift regardless of debounce
- Cooldown: minimum 45 seconds between interventions to prevent thrashing

**The modality library (the core novel piece):**

| Channel | Trigger | What Changes |
|---|---|---|
| Rhythm-led | Child has shown prior reengagement with beat/sound | Background score shifts to rhythmic pattern; concept delivery times to beat |
| Character-led | Child responds to animated faces | Friendly character enters scene, breaks fourth wall gently, re-invites |
| Color-flood | High arousal needed | Scene warms in color temperature, motion increases briefly then settles |
| Quiet reset | Overwhelm detected (very high latency + silence) | Scene simplifies to one element, all animation pauses, single soft audio cue |
| Novelty drop | Boredom pattern (mechanical tapping) | New element appears unexpectedly in corner of scene; wait for curiosity to pull |

**Within-session memory:** Tracks which interventions fired, whether engagement recovered within 30 seconds, and how long recovery held. Does not repeat failed interventions in the same session.

**LLM role:** Agent 2 is mostly rule-based with preference weights. Claude (`claude-sonnet-4-6`) is called only when the within-session history is ambiguous — "tried rhythm twice, worked once, didn't the second time; what next?" This keeps latency low where it must be low.

**Output:** Fires a `modalityShift` event to the frontend experience layer with a specific channel and intensity parameter.

---

### Agent 3 — Curriculum Agent
**Responsibility:** Decides *what concept* is being targeted and *in what order* across and within sessions. Owns the concept graph.

**The concept graph:**

Structured from the Head Start ELOF framework. The ELOF has five central domains for preschoolers: Approaches to Learning, Social and Emotional Development, Language and Literacy, Cognition (which splits into Mathematics Development and Scientific Reasoning), and Perceptual, Motor, and Physical Development. EchoMind targets three of these for the MVP: Language and Literacy, Mathematics Development, and Approaches to Learning.

The graph has three layers:
```
Domain → Subdomain → Concept Node → Indicator
```

**MVP concept nodes (18 total):**

*Mathematics Development:*
- Counting 1–5 (prerequisite: none)
- Counting 6–10 (prerequisite: counting 1–5)
- Shape recognition — circle, square, triangle (prerequisite: none)
- Size comparison — big/small, more/less (prerequisite: none)
- Pattern recognition AB (prerequisite: shape recognition)
- Pattern recognition ABC (prerequisite: pattern recognition AB)

*Language and Literacy:*
- Phoneme awareness — initial sounds (prerequisite: none)
- Rhyme recognition (prerequisite: phoneme awareness)
- Vocabulary — animal names (prerequisite: none)
- Vocabulary — color names (prerequisite: none)
- Vocabulary — action words (prerequisite: vocabulary — animal names)
- Letter recognition — A, B, C, D, E (prerequisite: none)

*Approaches to Learning:*
- Cause and effect — physical (prerequisite: none)
- Cause and effect — social (prerequisite: cause and effect — physical)
- Persistence — try again after failure (prerequisite: none)
- Curiosity-following — self-directed exploration (prerequisite: none)
- Turn-taking awareness (prerequisite: none)
- Sequence understanding — first/then/last (prerequisite: cause and effect — physical)

**Session planning:** At session start, Agent 3 reads the child's profile from Agent 4, selects 2–3 concept nodes in the child's current ZPD, and outputs a concept queue. During the session, Agent 3 listens for signals from Agent 2: if a concept triggers repeated disengagement, it flags that node and either attempts re-approach via a different modality or defers it to next session.

**Perseus integration:** Each concept node maps to 3–5 authored exercise items in Perseus JSON format. Perseus is Khan Academy's open source exercise system — a monorepo of npm packages containing the code to take a problem in the Perseus format, present it, allow interaction, and grade the learner's result. These are not Khan Academy's exercises — they are original items authored by the team in Perseus format, which means they render using the same battle-tested engine. For age 3–6, the items use image-radio widgets (tap the picture, not text) and sorter widgets (drag the items). No reading at any point.

**LLM role:** Claude is called at session start for concept sequencing, and mid-session when Agent 2 signals a concept is failing — "this child has disengaged twice on phoneme awareness initial sounds, tried rhythm and quiet reset, neither recovered; recommend next step." Claude reasons over the concept graph and the child profile and outputs a new queue.

---

### Agent 4 — Memory Agent
**Responsibility:** Persistence and communication. The only agent that writes to the database and generates human-readable output.

**Runs once per session end**, not real-time.

**What it reads:**
- Agent 1's session log: engagement score timeseries, baseline, vocal activity events
- Agent 2's intervention log: which channels fired, recovery outcomes
- Agent 3's concept log: which nodes were targeted, Perseus grading outcomes (correct/incorrect/skipped)

**What it writes to the DB:**
- Updated child profile: modality preference weights (rhythm: 0.73, character: 0.41, etc.), concept mastery status per node, average session depth before fatigue, time-of-day pattern
- Full session record for audit/trend

**What it generates via Claude:**

*Teacher summary (plain language, assessment-mapped):*
> "Mateo showed strong engagement across both math concepts today, completing all five counting-to-5 items correctly and maintaining attention for 14 minutes — longer than his previous average. He disengaged during the rhyme recognition activity and didn't recover until the character intervention fired. ELOF Mathematics: Counting and Cardinality — progressing. Language/Literacy: Phonological Awareness — needs revisit."

*Parent update (warmer, no jargon):*
> "Mateo had a great session today! He was really into counting and shapes — got every one right. He seemed less interested in the sound game, so we'll try that differently next time. Tonight you could try counting things at dinner together — he's ready for it."

**Tech:** FastAPI endpoint called after session close, Claude `claude-sonnet-4-6` with structured output via tool use, PostgreSQL for persistence via SQLAlchemy.

---

## 4. The Child Experience Layer

The frontend is a React/Next.js app. Sessions are structured as **concept worlds** — short (8–12 minute) themed environments:

- **The Forest** — counting, size comparison, pattern recognition
- **The Ocean** — color vocabulary, shape recognition, cause and effect
- **The Sky** — letter recognition, phoneme awareness, sequence understanding

Each world is a 2D scene built in React with Framer Motion for animation and Tone.js for generative audio. The VAD library integrates cleanly with React projects and requires only microphone permissions, running the Silero model on-device via ONNX.

Perseus exercise items are embedded as modal overlays triggered by scene interactions — the child taps a fish, a counting item appears, they tap their answer, the fish reacts. Perseus handles grading; the result is piped back to Agent 3.

The modality shift from Agent 2 is received via WebSocket and applied as a React state change — no reload, no visible transition. The scene just shifts.

---

## 5. Tech Stack

**Frontend:**
- Next.js 15 + React 19 + TypeScript
- Tailwind CSS for layout
- Framer Motion for scene animation
- Tone.js for generative audio and rhythm engine
- `@ricky0123/vad` for browser-native voice activity detection
- `@khanacademy/perseus` for exercise rendering
- Zustand for shared engagement state
- `react-use-websocket` for real-time agent communication

**Backend:**
- FastAPI (Python) — async, WebSocket native
- LangGraph for agent orchestration — LangGraph organizes agent actions as nodes in a directed graph, enabling conditional decision-making, parallel execution, and persistent state management
- Claude `claude-sonnet-4-6` via Anthropic SDK for Agents 2, 3, and 4
- PostgreSQL + SQLAlchemy for child profiles and session logs
- Redis for session state and agent message passing

**Infrastructure:**
- Single Docker Compose for local dev and demo
- Deployed to Railway or Render for hackathon demo

---

## 6. Data Flow Per Session

```
Child opens app
    → Session starts, 90-second baseline calibration
    → Agent 4 loads child profile → Agent 3 builds concept queue
    
Every 3 seconds:
    → Agent 1 reads mic energy + touch events → emits engagement score
    → Agent 2 checks score against threshold
        → If degraded: selects intervention → fires modalityShift to frontend
        → Frontend applies shift invisibly
    → Agent 3 checks if current concept should advance or defer
    
Child interacts with Perseus exercise:
    → Grade result → piped to Agent 3 → updates concept queue
    
Session ends (child closes, or 12 min limit):
    → Agent 4 reads full session log
    → Writes updated profile to DB
    → Calls Claude → generates teacher summary + parent update
    → Both summaries stored and surfaced in teacher/parent dashboard
```

---

## 7. Teacher Dashboard

A separate view (same Next.js app, separate route) showing:

- Class roster with per-child ELOF domain progress bars
- Today's session summaries — auto-generated, editable by teacher
- Modality preference map per child — visual radar chart showing which channels each child responds to
- Concept graph visualization — nodes colored by mastery status, filterable by child or by concept
- One-click parent send — teacher reviews Agent 4's parent update, clicks send, goes to parent via email or SMS

No data entry required from the teacher. Everything in the dashboard was generated from play sessions.

---

## 8. Hackathon Scope & Build Plan

For a 24-hour hackathon, the realistic demo scope is:

**Must ship:**
- The Forest world — one fully animated concept world with counting and shape recognition
- Agent 1 live and visible — a small debug overlay showing real-time engagement score updating
- Agent 2 with two intervention channels — rhythm and quiet reset
- Agent 3 with 6 concept nodes from the math domain — enough to show traversal
- 3 Perseus exercise items per concept node — 18 items total, all authored in-house
- Agent 4 generating one teacher summary at session end
- Teacher dashboard showing that summary

**Nice to have if time allows:**
- Second concept world (The Ocean)
- Parent update as a separate output from Agent 4
- Modality preference radar chart in teacher dashboard
- Session replay — show engagement score over time overlaid on the session timeline

**Explicitly descoped:**
- User auth (use a hardcoded demo child profile)
- Multiple children in the same session
- Mobile-native build (browser only)
- The Sky world

**Demo flow for judges (5 minutes):**
1. Open the child view — show The Forest loading, baseline calibration happening
2. Play normally for 60 seconds — show engagement score stable and high
3. Trigger disengagement (stop interacting, go silent) — show score drop, show Agent 2 fire rhythm intervention, show scene shift
4. Resume interaction — show score recover
5. Complete a Perseus exercise — show grade result update Agent 3's concept queue live
6. End session — show Agent 4 generate the teacher summary in real time
7. Switch to teacher dashboard — show the summary, the ELOF progress bar, the modality preference map

That demo tells the complete story of all four agents working together in under 5 minutes. Every agent is visible and its output is legible to a non-technical judge.

---

## 9. Why This Wins

The system solves three validated, research-backed gaps simultaneously from a single session. The child experience is genuinely novel — no reading, real-time modality adaptation, engagement-driven pacing. The teacher value is immediate and tangible — zero documentation work, ELOF-aligned observations, auto-generated and editable. The multi-agent architecture follows Anthropic's own recommended orchestrator-worker pattern, where a lead agent coordinates the process while delegating to specialized subagents that operate in parallel — which means the architecture is defensible and technically credible, not just a single LLM call dressed up as agents.

The name, EchoMind, carries the core concept: the platform echoes what the child is doing back into insights that serve teachers and parents, while the child's own sounds — their voice, their rhythm, their silences — are the primary input that drives the system.
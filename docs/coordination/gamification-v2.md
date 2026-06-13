# Gamification V2 — Maximum creativity, playful rewards (OC-3)

You are OC-3. Massively expand the gamification system. Target: 3-6 year olds who can't read.
Everything must feel magical, instant, and surprising. Read the existing code first:
- `echomind/gamification/engine.py`
- `echomind/schemas/gamification.py`

Then ADD to the system (do NOT remove existing mechanics — only add on top).

---

## New reward types to add to `StarType` enum

```python
# Add these to StarType:
lightning  = "lightning"   # answered in under 3 seconds
double_tap = "double_tap"  # 2 correct answers in a row within 60s
hat_trick  = "hat_trick"   # 3 correct answers in a row within 90s  
zen        = "zen"         # 10+ consecutive focus windows (deep flow state)
night_owl  = "night_owl"   # session after 7pm local hour (stored in signal ts)
early_bird = "early_bird"  # session before 9am local hour
explorer   = "explorer_star" # attempted concept from a DIFFERENT domain than last 3
bounce_back = "bounce_back" # correct answer within 30s of a modality shift (came back strong)
```

## New `PowerUp` system — `echomind/schemas/gamification.py`

Add:
```python
class PowerUpType(str, Enum):
    double_stars  = "double_stars"   # next correct answer worth 2x stars — lasts 60s
    shield        = "shield"         # next incorrect doesn't break streak — lasts 1 answer
    star_magnet   = "star_magnet"    # focus windows worth 20pts instead of 10 — lasts 120s
    rainbow_burst = "rainbow_burst"  # cosmetic only — triggers a rainbow animation on frontend
    time_warp     = "time_warp"      # speed window extends from 10s → 20s — lasts 60s

class PowerUp(BaseModel):
    power_up_type: PowerUpType
    granted_at: datetime
    expires_at: datetime
    used: bool = False

class LevelUpEvent(BaseModel):
    child_id: str
    old_level: int
    new_level: int
    new_level_name: str    # e.g. "Star Explorer" (see level names below)
    ts: datetime

class StreakMilestone(BaseModel):
    child_id: str
    streak_type: str       # "correct" or "focus"
    count: int
    ts: datetime
```

## Level names (replace raw numbers with names in GameState)

Add `level_name: str` to `GameState`. Map:
```
0  → "Seedling"
1  → "Sprout"
2  → "Blossom"
3  → "Star Chaser"
4  → "Moon Dancer"
5  → "Sun Keeper"
6  → "Sky Rider"
7  → "Cloud Jumper"
8  → "Rainbow Maker"
9  → "Dream Weaver"
10 → "EchoMind Champion"
```

## Power-up grant rules (in `GamificationEngine`)

Grant power-ups in these situations:
- After every 5th badge earned → grant `rainbow_burst` (pure delight, no gameplay effect)
- When multiplier reaches 2.0x → grant `star_magnet` (reward the focus streak)
- When multiplier reaches 3.0x → grant `double_stars` (peak flow reward)
- On `hat_trick` star earned → grant `shield` (protect the streak)
- On `zen` star earned → grant `time_warp` (they're in the zone, give them more time)

## Redis keys for power-ups

- `game:{sid}:powerups` — Redis LIST of PowerUp JSON strings (active power-ups this session)
- `game:{child_id}:total_powerups` — INT (lifetime count, fun stat)

## New `ComboEvent` — chain reactions

When multiple reward events fire in the same `on_grade()` call (e.g. speed + streak + hat_trick
all at once), emit a `ComboEvent`:

```python
class ComboEvent(BaseModel):
    session_id: str
    child_id: str
    stars: list[StarType]   # all star types earned in one action
    total_value: int        # sum of all values (before multiplier)
    multiplier: float
    final_value: int        # total_value * multiplier, rounded to int
    ts: datetime
```

Publish `ComboEvent` to `game:{sid}:combos` pub/sub channel when 2+ stars fire at once.

## New API endpoints — add to `echomind/api/app.py`

```
GET  /sessions/{sid}/powerups          → list[PowerUp]   (active power-ups this session)
GET  /children/{child_id}/level        → {level, level_name, total_stars, stars_to_next_level}
WS   /sessions/{sid}/game/combos       → stream ComboEvent JSON (pub/sub game:{sid}:combos)
POST /sessions/{sid}/powerup/activate  → body: {power_up_type: str} → activates it, returns PowerUp
```

`stars_to_next_level = ((level + 1) * 100) - total_stars` (next level threshold).

## Playful reward messages — `echomind/gamification/messages.py`

Create a lookup of fun short messages (for each StarType) the front-end can display.
These are 2-5 word exclamations — no full sentences, no reading required (icons + audio cues):

```python
REWARD_MESSAGES = {
    StarType.focus:      ["✨ Amazing focus!", "🌟 You're glowing!", "💫 Super steady!"],
    StarType.speed:      ["⚡ Lightning fast!", "🚀 Zoom zoom!", "💨 So speedy!"],
    StarType.streak:     ["🔥 On fire!", "⭐ Keep going!", "🎯 Bullseye!"],
    StarType.brave:      ["🦁 So brave!", "🏆 Challenge accepted!", "💪 Strong learner!"],
    StarType.comeback:   ["🌈 Bounce back!", "💥 Never give up!", "🎉 You did it!"],
    StarType.lightning:  ["⚡⚡ LIGHTNING!", "🌩️ Speed master!", "💫 Blink and done!"],
    StarType.double_tap: ["2️⃣ Double power!", "✌️ Two in a row!", "🎊 Double win!"],
    StarType.hat_trick:  ["🎩 Hat trick!", "3️⃣ Three-peat!", "🌟🌟🌟 Triple star!"],
    StarType.zen:        ["🧘 In the zone!", "🌊 Pure flow!", "☮️ Zen master!"],
    StarType.explorer_star: ["🗺️ Explorer!", "🔭 New world!", "🌍 Adventurer!"],
    StarType.bounce_back: ["🏀 Bounce back!", "💪 So strong!", "🌟 Came back!"],
    PowerUpType.double_stars: ["✨×2 Double stars!", "⭐⭐ Power up!", "🌟 Double magic!"],
    PowerUpType.shield:  ["🛡️ Protected!", "💎 Shielded!", "🔰 Armor on!"],
    PowerUpType.star_magnet: ["🧲 Star magnet!", "💫 Magnet mode!", "⭐ Stars incoming!"],
    PowerUpType.rainbow_burst: ["🌈 RAINBOW!", "✨🌈✨ Magical!", "🎨 Rainbow burst!"],
    PowerUpType.time_warp: ["⏰ Time warp!", "🕐 Slowed down!", "⌛ Extra time!"],
}

def get_reward_message(reward_type) -> str:
    """Returns a random message for the given reward type."""
    import random
    messages = REWARD_MESSAGES.get(reward_type, ["⭐ Amazing!"])
    return random.choice(messages)
```

Include `message` field in `RewardEvent` (the random message string).

## Include `message` in `RewardEvent`

Add `message: str = ""` to `RewardEvent` in `echomind/schemas/gamification.py`.
Set it in the engine when creating reward events.

## Tests — add to `tests/gamification/`

Add `tests/gamification/test_gamification_v2.py`:
- `test_lightning_star` — grade with response_time_s < 3 → lightning star emitted
- `test_hat_trick` — 3 correct grades in 90s → hat_trick star on 3rd grade
- `test_powerup_granted_on_hat_trick` — hat_trick → shield power-up in session powerups
- `test_combo_event` — speed + streak firing together → ComboEvent published
- `test_level_name` — GameState has correct level_name for given total_stars
- `test_reward_message` — RewardEvent has non-empty message field

All default suite (no @integration).

## Own ONLY
`echomind/gamification/engine.py`, `echomind/gamification/messages.py` (new),
`echomind/schemas/gamification.py`, `echomind/api/app.py`,
`tests/gamification/test_gamification_v2.py` (new).
Do NOT touch graph/runtime.py (OC-4 is editing it), agents, llm, data, db.

## Finish
- `uv run pytest -m "not integration"` full suite green (213+ + new tests, no regressions)
- Commit as `feat(OC-3): gamification v2 — power-ups, combos, level names, playful rewards`
- Write `/tmp/echomind-result-w654251f463dbfc-3-gami-v2.md` ending with `===DONE===`
  Include: new star types added, power-up types, new endpoints, test count.

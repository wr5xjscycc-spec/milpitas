"""Seed the demo child profile (Mateo) so the live app matches the product mockups.

Idempotent: upserts a single child_profiles row. Run from the repo root:

    .venv/bin/python -m scripts.seed_demo
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from echomind.db.base import ChildProfileModel
from echomind.db.session import SessionLocal

CHILD_ID = "child_mateo"
TOTAL_XP = 340
STREAK_DAYS = 5

# Concept IDs come from echomind's concept graph (the frontend relabels them for display).
# "mastered" drives the green check + unlocks the next concept on the Domain Hub.
CONCEPT_MASTERY = {
    "fractions_equivalence": "mastered",      # Math — first concept mastered
    "main_idea_and_details": "mastered",      # ELA  — first concept mastered
    # A little extra progression so the profile isn't a single data point:
    "decimal_place_value": "progressing",
    "vocabulary_context_clues": "progressing",
}


def seed() -> None:
    today = datetime.now(timezone.utc)
    today_str = today.date().isoformat()

    db = SessionLocal()
    try:
        row = db.execute(
            select(ChildProfileModel).where(ChildProfileModel.child_id == CHILD_ID)
        ).scalar_one_or_none()

        if row is None:
            row = ChildProfileModel(
                child_id=CHILD_ID,
                modality_weights={},
                concept_mastery=dict(CONCEPT_MASTERY),
                avg_session_depth_s=0.0,
                time_of_day_pattern={},
                updated_at=today,
                total_xp=TOTAL_XP,
                streak_days=STREAK_DAYS,
                last_session_date=today_str,
            )
            db.add(row)
            action = "created"
        else:
            row.concept_mastery = dict(CONCEPT_MASTERY)
            row.total_xp = TOTAL_XP
            row.streak_days = STREAK_DAYS
            row.last_session_date = today_str
            row.updated_at = today
            action = "updated"

        db.commit()
        print(
            f"Seeded {CHILD_ID} ({action}): "
            f"total_xp={TOTAL_XP}, streak_days={STREAK_DAYS}, "
            f"mastered={[k for k, v in CONCEPT_MASTERY.items() if v == 'mastered']}"
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed()

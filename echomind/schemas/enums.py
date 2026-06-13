from enum import Enum


class Domain(str, Enum):
    math = "math"
    language_literacy = "language_literacy"
    approaches_to_learning = "approaches_to_learning"


class ModalityChannel(str, Enum):
    rhythm_led = "rhythm_led"
    character_led = "character_led"
    color_flood = "color_flood"
    quiet_reset = "quiet_reset"
    novelty_drop = "novelty_drop"


class InterventionTrigger(str, Enum):
    debounce = "debounce"
    hard_floor = "hard_floor"


class GradeOutcome(str, Enum):
    correct = "correct"
    incorrect = "incorrect"
    skipped = "skipped"


class MasteryStatus(str, Enum):
    not_started = "not_started"
    progressing = "progressing"
    mastered = "mastered"
    needs_revisit = "needs_revisit"

"""Rule engine: decides the *structure* of the plan (split, sets, reps, rest)."""
from dataclasses import dataclass

from .profile import Goal, UserProfile

# Split by number of training days (max 6, one rest day minimum).
SPLITS: dict[int, list[str]] = {
    1: ["Full Body"],
    2: ["Full Body", "Full Body"],
    3: ["Full Body", "Full Body", "Full Body"],
    4: ["Upper", "Lower", "Upper", "Lower"],
    5: ["Push", "Pull", "Legs", "Upper", "Lower"],
    6: ["Push", "Pull", "Legs", "Push", "Pull", "Legs"],
}

# Body-part names follow the exercise dataset.
SPLIT_BODY_PARTS: dict[str, list[str]] = {
    "Full Body": ["Chest", "Lats", "Quadriceps", "Shoulders", "Abdominals", "Hamstrings"],
    "Upper": ["Chest", "Lats", "Shoulders", "Middle Back", "Biceps", "Triceps"],
    "Lower": ["Quadriceps", "Hamstrings", "Glutes", "Calves", "Abdominals"],
    "Push": ["Chest", "Shoulders", "Triceps", "Chest", "Abdominals"],
    "Pull": ["Lats", "Middle Back", "Biceps", "Lower Back"],
    "Legs": ["Quadriceps", "Hamstrings", "Glutes", "Calves"],
}

# Weekday layout that keeps rest days spread out.
WEEKDAYS: dict[int, list[str]] = {
    1: ["Sun"],
    2: ["Sun", "Wed"],
    3: ["Sun", "Tue", "Thu"],
    4: ["Sun", "Mon", "Wed", "Thu"],
    5: ["Sun", "Mon", "Tue", "Thu", "Fri"],
    6: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri"],
}


@dataclass(frozen=True)
class TrainingParams:
    sets: int
    reps: str
    rest_seconds: int
    exercises_per_session: int
    preferred_types: tuple[str, ...]
    cardio_finisher: bool


_GOAL_BASE = {
    Goal.MUSCLE_GAIN: dict(sets=4, reps="8-12", rest_seconds=90, preferred_types=("Strength", "Powerlifting"), cardio=False),
    Goal.WEIGHT_LOSS: dict(sets=3, reps="12-15", rest_seconds=45, preferred_types=("Strength", "Plyometrics"), cardio=True),
    Goal.MAINTENANCE: dict(sets=3, reps="10-12", rest_seconds=60, preferred_types=("Strength",), cardio=False),
}


def build_structure(profile: UserProfile) -> tuple[list[str], TrainingParams, list[str]]:
    """Return (split per training day, training parameters, notes)."""
    notes: list[str] = []
    days = profile.days_per_week
    if days > 6:
        days = 6
        notes.append("7 days requested: capped at 6 training days to keep one rest day.")
    split = SPLITS[days]

    base = _GOAL_BASE[profile.goal]
    sets, n_ex = base["sets"], 6
    if profile.experience == 1:
        sets = max(2, sets - 1)
        n_ex = 5
        notes.append("Beginner: reduced volume. Focus on form before adding load.")
    elif profile.experience == 3:
        sets += 1
        n_ex = 7

    params = TrainingParams(
        sets=sets,
        reps=base["reps"],
        rest_seconds=base["rest_seconds"],
        exercises_per_session=n_ex,
        preferred_types=base["preferred_types"],
        cardio_finisher=base["cardio"],
    )

    if profile.bmi_category == "underweight" and profile.goal == Goal.WEIGHT_LOSS:
        notes.append("BMI is in the underweight range: weight loss is not advised. Consider maintenance or muscle gain.")
    if profile.goal == Goal.MUSCLE_GAIN:
        notes.append("Muscle gain: progressively add load or reps each week.")
    if profile.experience == 3:
        notes.append("Expert: the catalogue has few expert exercises, so extra sets are used for progression.")
    notes.append("General guidance only, not medical advice. Warm up first and stop if you feel pain.")
    return split, params, notes


def estimate_session_hours(params: TrainingParams) -> float:
    """Rough session length: warm-up + work/rest per exercise (+ cardio)."""
    per_exercise_min = params.sets * (0.75 + params.rest_seconds / 60) + 1
    total_min = 10 + params.exercises_per_session * per_exercise_min
    if params.cardio_finisher:
        total_min += 15
    return round(total_min / 60, 2)

"""Ties everything together: profile -> rules -> exercise selection -> weekly plan."""
from dataclasses import dataclass, field, asdict
from pathlib import Path

import numpy as np

from . import config as C
from .calorie_model import CalorieEstimator
from .data_loader import load_exercises
from .profile import UserProfile
from .rules import SPLIT_BODY_PARTS, WEEKDAYS, build_structure, estimate_session_hours
from .selector import ExerciseSelector


@dataclass
class SessionPlan:
    day: str
    focus: str
    sets: int
    reps: str
    rest_seconds: int
    est_minutes: int
    exercises: list[dict]
    cardio_finisher: dict | None = None
    est_calories: int | None = None


@dataclass
class WeeklyPlan:
    summary: dict
    sessions: list[SessionPlan]
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    def to_text(self) -> str:
        s = self.summary
        lines = [
            f"WEEKLY PLAN  |  goal: {s['goal']}  |  level: {s['level']}  |  "
            f"{s['days_per_week']} days/week  |  BMI {s['bmi']} ({s['bmi_category']})",
            "=" * 78,
        ]
        for sess in self.sessions:
            cal = f", ~{sess.est_calories} kcal" if sess.est_calories else ""
            lines.append(f"\n{sess.day}: {sess.focus}  ({sess.est_minutes} min{cal})")
            lines.append(f"  {sess.sets} sets x {sess.reps} reps, rest {sess.rest_seconds}s")
            for i, ex in enumerate(sess.exercises, 1):
                lines.append(f"  {i}. {ex['title']}  [{ex['body_part']} | {ex['equipment']} | {ex['level']}]")
            if sess.cardio_finisher:
                lines.append(f"  + Cardio finisher (15 min): {sess.cardio_finisher['title']}")
        lines.append("\nNotes:")
        lines.extend(f"  - {n}" for n in self.notes)
        return "\n".join(lines)


class WorkoutRecommender:
    def __init__(self, exercises, calorie_estimator: CalorieEstimator | None = None):
        self.selector = ExerciseSelector(exercises)
        self.calorie_estimator = calorie_estimator

    @classmethod
    def from_csv(cls, exercises_csv: Path | str = C.EXERCISES_CSV, use_calorie_model: bool = True):
        estimator = CalorieEstimator.load() if use_calorie_model else None
        return cls(load_exercises(exercises_csv), estimator)

    def recommend(self, profile: UserProfile, seed: int | None = None) -> WeeklyPlan:
        rng = np.random.default_rng(seed)
        split, params, notes = build_structure(profile)
        days = WEEKDAYS[len(split)]
        hours = estimate_session_hours(params)

        used: set[str] = set()
        sessions: list[SessionPlan] = []
        for day, focus in zip(days, split):
            exercises = self.selector.pick(
                SPLIT_BODY_PARTS[focus], profile.level_name, profile.equipment,
                params.exercises_per_session, params.preferred_types, used, rng)
            used.update(e["title"] for e in exercises)

            cardio = None
            if params.cardio_finisher:
                cardio = self.selector.pick_cardio(profile.level_name, profile.equipment, used, rng)
                if cardio:
                    used.add(cardio["title"])

            calories = (self.calorie_estimator.predict(profile, hours)
                        if self.calorie_estimator else None)
            sessions.append(SessionPlan(
                day=day, focus=focus, sets=params.sets, reps=params.reps,
                rest_seconds=params.rest_seconds, est_minutes=int(hours * 60),
                exercises=exercises, cardio_finisher=cardio, est_calories=calories))

            if len(exercises) < params.exercises_per_session:
                notes.append(f"{day} ({focus}): only {len(exercises)} exercises matched your equipment.")

        summary = {
            "goal": profile.goal.value, "level": profile.level_name,
            "days_per_week": len(split), "bmi": round(profile.bmi, 2),
            "bmi_category": profile.bmi_category, "equipment": profile.equipment,
        }
        return WeeklyPlan(summary=summary, sessions=sessions, notes=notes)

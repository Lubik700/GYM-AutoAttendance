"""
Place at: app/ml_recommender.py

Adapter between FitTrack and the separate `workout_recommender` project.

  generate_plan_data(...)  ->  {"days": [{day, is_rest_day, focus, exercises:[...]}, ...]}

The returned dict is exactly what plan_storage.save_plan_data() saves. Any problem
(missing files, model error, plan that breaks a safety rule) raises an exception,
and the caller falls back to the rule-based plan.
"""
import logging
import random
import re
import sys
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger(__name__)

# Folder that contains the `workout_recommender` package plus its data\ and models\ folders.
ML_FOLDER_NAME = 'workout_recommender_project'

GOAL_MAP = {'gain': 'muscle_gain', 'maintain': 'maintenance', 'lose': 'weight_loss'}
EXPERIENCE_MAP = {'beginner': 1, 'intermediate': 2, 'advanced': 3}

# High impact: removed for obese members.
HIGH_IMPACT_WORDS = ('jump', 'hop', 'burpee', 'plyo', 'bound', 'sprint', 'skip', 'high knee',
                     'man-maker', 'manmaker', 'half jack', 'jumping jack',
                     'mountain climber', 'bear crawl', 'high kick', 'fast kick', 'fire feet')

# Bodyweight pulling is too hard for obese members who are not advanced.
HEAVY_BODYWEIGHT_WORDS = ('pull-up', 'pullup', 'chin-up', 'chin up')

# Never suggested to anyone: needs special equipment, a partner or supervision.
BLOCKED_WORDS = ('bfr',                       # blood-flow-restriction training
                 'neck bridge',               # loads the neck
                 'partner',                   # needs another person
                 'dislocation',               # shoulder dislocation stretch
                 'guillotine',                # bar lowered to the neck
                 'rear pull-up', 'behind the neck')   # behind-the-neck pulling strains the shoulders

# Stretches, foam rolling and mobility drills are not strength exercises.
MOBILITY_PATTERN = re.compile(r'stretch|\bsmr\b|foam roll|circles?\b|90/90', re.IGNORECASE)

# Skill-heavy or specialist movements: only for advanced members (experience level 3).
ADVANCED_WORDS = ('muscle up', 'muscle-up', 'kipping', 'man-maker', 'manmaker', 'chains',
                  'snatch', 'clean and jerk', 'handstand', 'planche',
                  'single-arm push-up', 'one-arm push-up', 'archer', 'pistol',
                  'typewriter', 'roll-out', 'rollout', 'gorilla chin',
                  'glute ham raise', 'pull-over to press')

# Holds and poses are timed, not counted in reps.
TIMED_WORDS = ('pose', 'hold', 'isometric', 'plank')
TIMED_REPS = '30-45 sec'

# Brand prefixes from the exercise dataset, removed from the displayed name.
BRAND_PREFIX = re.compile(r'^(Holman|FYR2|FYR|MetaBurn|Total Fitness|Paul Carter|King Maker|'
                          r'30 (?:Arms|Legs|Back|Chest|Biceps|Triceps|Shoulders|Abs)|'
                          r'AM|UP|UNS|UN|HM|TBS)\s+')
MIN_EXERCISES_PER_DAY = 3
MAX_ATTEMPTS = 5          # the recommender picks exercises randomly, so a rejected plan is simply re-drawn


# ---------------------------------------------------------------- loading
def _ml_root():
    from django.conf import settings
    return Path(settings.BASE_DIR) / "workout_recommender_project"


@lru_cache(maxsize=1)
def _recommender(use_calorie_model=True):
    root = str(_ml_root())

    if root not in sys.path:
        sys.path.insert(0, root)

    from workout_recommender_project.workout_recommender import WorkoutRecommender

    return WorkoutRecommender.from_csv(
        use_calorie_model=use_calorie_model
    )

def _day_choices():
    from .models import DAY_CHOICES
    return DAY_CHOICES


# ---------------------------------------------------------------- conversion (pure, testable)
def _has_word(text, words):
    t = str(text).lower()
    return any(word in t for word in words)


def _is_high_impact(text):
    return _has_word(text, HIGH_IMPACT_WORDS)


def _allowed(title, *, obese, experience):
    """False if this exercise should not appear in the member's plan."""
    if _has_word(title, BLOCKED_WORDS) or MOBILITY_PATTERN.search(title):
        return False
    if experience < 3 and _has_word(title, ADVANCED_WORDS):
        return False
    if obese and _is_high_impact(title):
        return False
    if obese and experience < 3 and _has_word(title, HEAVY_BODYWEIGHT_WORDS):
        return False
    return True


def _clean_title(title):
    cleaned = BRAND_PREFIX.sub('', title.strip(), count=1)
    return cleaned if len(cleaned) >= 4 else title.strip()


def _finisher_to_exercise(finisher, order):
    if isinstance(finisher, dict):
        name = next((str(finisher[k]) for k in ('title', 'name', 'activity', 'type') if finisher.get(k)),
                    'Cardio finisher')
        minutes = next((finisher[k] for k in ('minutes', 'duration_min', 'duration') if finisher.get(k)), None)
        if isinstance(minutes, (int, float)):
            reps = f"{minutes:g} min"
        else:
            reps = str(minutes) if minutes else '10 min'
    else:
        name, reps = str(finisher), '10 min'
    return {'name': name[:150], 'sets': 1, 'reps': reps[:50], 'notes': 'Cardio finisher', 'order': order}


def convert_plan(raw, *, bmi, days_per_week, day_choices, experience=2):
    """Converts the recommender's output into FitTrack's plan format and enforces safety rules."""
    lookup = {}
    for key, label in day_choices:
        lookup[str(key).lower()[:3]] = key
        lookup[str(label).lower()[:3]] = key

    obese = float(bmi) >= 30
    days_out, used = [], set()

    for session in raw.get('sessions') or []:
        key = lookup.get(str(session.get('day', '')).strip().lower()[:3])
        if key is None or key in used:
            continue

        exercises = []
        for ex in session.get('exercises') or []:
            title = str(ex.get('title', '')).strip()
            if not title:
                continue
            if not _allowed(title, obese=obese, experience=experience):
                continue
            timed = _has_word(title, TIMED_WORDS)
            notes = ' \u00b7 '.join(str(b) for b in (ex.get('body_part'), ex.get('equipment')) if b)
            if session.get('rest_seconds'):
                notes += f" \u00b7 rest {int(session['rest_seconds'])}s"
            sets = max(1, min(int(session.get('sets') or 3), 8))
            exercises.append({
                'name': _clean_title(title)[:150],
                'sets': min(sets, 3) if timed else sets,
                'reps': TIMED_REPS if timed else str(session.get('reps') or '10')[:50],
                'notes': notes[:200],
                'order': len(exercises),
            })

        finisher = session.get('cardio_finisher')
        if finisher:
            candidate = _finisher_to_exercise(finisher, len(exercises))
            if _allowed(candidate['name'], obese=obese, experience=experience):
                exercises.append(candidate)

        if len(exercises) < MIN_EXERCISES_PER_DAY:
            raise ValueError(f"{session.get('day')} has too few suitable exercises ({len(exercises)})")

        focus = str(session.get('focus', ''))

        days_out.append({
            'day': key,
            'is_rest_day': False,
         'focus': focus[:100],
            'est_minutes': int(session.get('est_minutes') or 0),
            'est_calories': (
                int(round(session['est_calories']))
                if session.get('est_calories') is not None
             else None
         ),
         'exercises': exercises
        })
        used.add(key)

    if len(days_out) != int(days_per_week):
        raise ValueError(f"expected {days_per_week} training days, got {len(days_out)}")

    for key, _label in day_choices:
        if key not in used:
            days_out.append({'day': key, 'is_rest_day': True, 'focus': '', 'exercises': []})
    order = {k: i for i, (k, _l) in enumerate(day_choices)}
    days_out.sort(key=lambda d: order[d['day']])
    return {'days': days_out}


# ---------------------------------------------------------------- public API
def generate_plan_data(*, age, height_cm, weight_kg, bmi, goal, experience, days_per_week,
                       equipment, gender=None, seed=None, use_calorie_model=True):
    """
    goal: 'gain' | 'maintain' | 'lose'           experience: 'beginner' | 'intermediate' | 'advanced' (or 1-3)
    equipment: list of names exactly as in the exercise dataset (e.g. 'Body Only', 'Dumbbell')
    """
    recommender = _recommender(use_calorie_model=use_calorie_model)          # also puts the ML folder on sys.path
    from workout_recommender_project.workout_recommender import UserProfile

    # Safety rule applied BEFORE the model runs: never a fat-loss plan for an underweight member
    if float(bmi) < 18.5 and goal == 'lose':
        goal = 'gain'

    exp = EXPERIENCE_MAP.get(experience) if isinstance(experience, str) else int(experience)
    if exp is None:
        exp = 1

    equipment_list = [e.strip() for e in (equipment or []) if e and e.strip()]
    if 'Body Only' not in equipment_list:
        equipment_list.append('Body Only')    # bodyweight exercises are always possible

    profile = UserProfile(
        age=int(age), height_cm=float(height_cm), weight_kg=float(weight_kg),
        goal=GOAL_MAP[goal], experience=exp, days_per_week=int(days_per_week),
        gender=(gender or 'Unspecified').strip().capitalize(),
        equipment=equipment_list,
    )
    day_choices = _day_choices()
    attempts = 1 if seed is not None else MAX_ATTEMPTS     # a fixed seed always gives the same plan
    last_error = None
    for attempt in range(attempts):
        attempt_seed = seed if (seed is not None or attempt == 0) else random.randrange(1, 10**6)
        raw = recommender.recommend(profile, seed=attempt_seed).to_dict()
        try:
            return convert_plan(raw, bmi=bmi, days_per_week=days_per_week,
                                day_choices=day_choices, experience=exp)
        except ValueError as exc:
            last_error = exc
            logger.info("Recommender attempt %s/%s rejected: %s", attempt + 1, attempts, exc)
    raise ValueError(f"No acceptable plan after {attempts} attempts: {last_error}")
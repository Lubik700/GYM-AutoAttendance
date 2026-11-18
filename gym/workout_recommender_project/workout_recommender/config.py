"""Central configuration: paths, column names and constants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"

GYM_MEMBERS_CSV = DATA_DIR / "gym_members_exercise_tracking.csv"
EXERCISES_CSV = DATA_DIR / "megaGymDataset.csv"
CALORIE_MODEL_PATH = MODELS_DIR / "calorie_model.joblib"
CALORIE_METRICS_PATH = MODELS_DIR / "calorie_model_metrics.json"

RANDOM_STATE = 42

# Only show calorie estimates if the model explains at least this much variance (CV R^2).
MIN_R2_TO_SHOW_CALORIES = 0.5

# ---- Exercise dataset columns -------------------------------------------------
EX_TITLE = "Title"
EX_TYPE = "Type"
EX_BODY_PART = "BodyPart"
EX_EQUIPMENT = "Equipment"
EX_LEVEL = "Level"
EX_RATING = "Rating"  # optional

# ---- Gym members dataset columns ---------------------------------------------
GM_AGE = "Age"
GM_GENDER = "Gender"
GM_WEIGHT = "Weight (kg)"
GM_HEIGHT = "Height (m)"
GM_EXPERIENCE = "Experience_Level"
GM_FREQUENCY = "Workout_Frequency (days/week)"
GM_DURATION = "Session_Duration (hours)"
GM_CALORIES = "Calories_Burned"
GM_WORKOUT_TYPE = "Workout_Type"
GM_BMI = "BMI"

LEVEL_NAMES = {1: "Beginner", 2: "Intermediate", 3: "Expert"}
DEFAULT_EQUIPMENT = ["Body Only", "Dumbbell"]

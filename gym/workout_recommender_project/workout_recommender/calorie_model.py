"""Optional ML component: estimate calories burned per session.

Unlike Workout_Type, calories are strongly related to duration, weight and experience,
so a regression model has real signal to learn from.
"""
import json
from dataclasses import dataclass

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import KFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from . import config as C
from .profile import UserProfile

NUMERIC = [C.GM_AGE, C.GM_WEIGHT, C.GM_HEIGHT, C.GM_EXPERIENCE, C.GM_FREQUENCY, C.GM_DURATION]
CATEGORICAL = [C.GM_GENDER]


def _build_pipeline() -> Pipeline:
    pre = ColumnTransformer([
        ("num", StandardScaler(), NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
    ])
    model = RandomForestRegressor(n_estimators=300, min_samples_leaf=3,
                                  random_state=C.RANDOM_STATE, n_jobs=-1)
    return Pipeline([("pre", pre), ("model", model)])


def train(df: pd.DataFrame) -> dict:
    """Cross-validate, fit on all data, save model + metrics. Returns the metrics."""
    cols = NUMERIC + CATEGORICAL + [C.GM_CALORIES]
    data = df[cols].dropna()
    X, y = data[NUMERIC + CATEGORICAL], data[C.GM_CALORIES]

    pipe = _build_pipeline()
    cv = KFold(n_splits=5, shuffle=True, random_state=C.RANDOM_STATE)
    res = cross_validate(pipe, X, y, cv=cv, scoring=("r2", "neg_mean_absolute_error"))
    metrics = {
        "n_rows": int(len(data)),
        "cv_r2_mean": float(res["test_r2"].mean()),
        "cv_r2_std": float(res["test_r2"].std()),
        "cv_mae_mean": float(-res["test_neg_mean_absolute_error"].mean()),
    }

    pipe.fit(X, y)
    C.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, C.CALORIE_MODEL_PATH)
    C.CALORIE_METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    return metrics


@dataclass
class CalorieEstimator:
    pipeline: Pipeline
    metrics: dict

    @classmethod
    def load(cls) -> "CalorieEstimator | None":
        """Return an estimator if a trained model exists and is good enough, else None."""
        if not (C.CALORIE_MODEL_PATH.exists() and C.CALORIE_METRICS_PATH.exists()):
            return None
        metrics = json.loads(C.CALORIE_METRICS_PATH.read_text())
        if metrics.get("cv_r2_mean", 0) < C.MIN_R2_TO_SHOW_CALORIES:
            return None
        return cls(joblib.load(C.CALORIE_MODEL_PATH), metrics)

    def predict(self, profile: UserProfile, duration_hours: float) -> int:
        row = pd.DataFrame([{
            C.GM_AGE: profile.age,
            C.GM_WEIGHT: profile.weight_kg,
            C.GM_HEIGHT: profile.height_m,
            C.GM_EXPERIENCE: profile.experience,
            C.GM_FREQUENCY: profile.days_per_week,
            C.GM_DURATION: duration_hours,
            C.GM_GENDER: profile.gender,
        }])
        return int(round(float(self.pipeline.predict(row)[0]), -1))

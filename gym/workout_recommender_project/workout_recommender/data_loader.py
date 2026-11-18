"""Loading and light cleaning of the two datasets."""
from pathlib import Path

import pandas as pd

from . import config as C


def _require(df: pd.DataFrame, cols: list[str], name: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise KeyError(
            f"{name} is missing columns {missing}. "
            f"Found: {list(df.columns)}. Adjust the names in workout_recommender/config.py."
        )


def load_exercises(path: Path | str = C.EXERCISES_CSV) -> pd.DataFrame:
    """Load the exercise catalogue and keep only usable rows."""
    df = pd.read_csv(path)
    _require(df, [C.EX_TITLE, C.EX_TYPE, C.EX_BODY_PART, C.EX_EQUIPMENT, C.EX_LEVEL], "Exercises CSV")

    df = df.dropna(subset=[C.EX_TITLE, C.EX_BODY_PART, C.EX_LEVEL]).copy()
    df[C.EX_EQUIPMENT] = df[C.EX_EQUIPMENT].fillna("Not specified")
    df[C.EX_TYPE] = df[C.EX_TYPE].fillna("Strength")
    for col in (C.EX_TITLE, C.EX_BODY_PART, C.EX_EQUIPMENT, C.EX_TYPE, C.EX_LEVEL):
        df[col] = df[col].astype(str).str.strip()
    df = df.drop_duplicates(subset=[C.EX_TITLE]).reset_index(drop=True)
    return df


def load_gym_members(path: Path | str = C.GYM_MEMBERS_CSV) -> pd.DataFrame:
    """Load the gym members dataset."""
    df = pd.read_csv(path)
    _require(df, [C.GM_AGE, C.GM_WEIGHT, C.GM_HEIGHT, C.GM_EXPERIENCE], "Gym members CSV")
    return df
